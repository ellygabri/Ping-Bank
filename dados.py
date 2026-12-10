import json
import os
import stat
import tempfile
from datetime import date
from math import isfinite
from agencias import Agencia
from clientes import Cliente
from contas import ContaCorrente, ContaPoupanca, Transacao, HistoricoContaCliente

ARQUIVO_DADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados_bancarios.json")

TIPO_CORRENTE = "ContaCorrente"
TIPO_POUPANCA = "ContaPoupanca"


# Lê o banco na abertura e verifica o arquivo existente antes do salvamento.
def _ler_json(arquivo):
    try:
        with open(arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as erro:
        raise ValueError(f"Não foi possível ler o banco em {arquivo}: {erro}") from erro

    if not isinstance(dados, list):
        raise ValueError(f"A raiz de {arquivo} deve ser uma lista de agências.")

    numeros_agencias = set()
    for dados_agencia in dados:
        if not isinstance(dados_agencia, dict) or "numero" not in dados_agencia:
            raise ValueError(f"Agência inválida em {arquivo}.")
        numero = str(dados_agencia["numero"]).strip()
        if not numero or numero in numeros_agencias:
            raise ValueError(f"Número de agência vazio ou duplicado em {arquivo}.")
        numeros_agencias.add(numero)
        if not isinstance(dados_agencia.get("nome", ""), str) or not isinstance(dados_agencia.get("endereco", ""), str):
            raise ValueError(f"Nome ou endereço de agência inválido em {arquivo}.")
        if not isinstance(dados_agencia.get("clientes", []), list):
            raise ValueError(f"Clientes da agência devem formar uma lista em {arquivo}.")

    return dados


def _criar_conta(dados_conta, agencia):
    """Recria a ContaCorrente ou ContaPoupanca de um dicionário. Devolve None se o tipo é desconhecido."""
    tipo = dados_conta.get("tipo")
    numero = dados_conta["numero"]
    saldo = dados_conta["saldo"]

    if tipo == TIPO_POUPANCA:
        taxa = dados_conta.get("taxaRendimento", ContaPoupanca.TAXA_RENDIMENTO_PADRAO)
        conta = ContaPoupanca(numero, saldo, taxa)

    elif tipo == TIPO_CORRENTE:
        conta = ContaCorrente(numero, saldo, dados_conta.get("tarifaMensal", 0.0))
        conta._limiteChequeEspecial = dados_conta.get("limiteChequeEspecial", conta._limiteChequeEspecial)
        conta._chavesPix = list(dados_conta.get("chavesPix", []))

    else:
        return None

    conta.agencia = agencia
    transacoes = dados_conta.get("transacoes", [])
    if not isinstance(transacoes, list):
        raise ValueError("Histórico deve ser uma lista.")
    # Se uma transação estiver inválida, preservar a conta original inteira,
    # evitando reconstruir um histórico incompleto ou inventar datas.
    for item in transacoes:
        if not isinstance(item, dict):
            raise ValueError("Transação inválida.")
        tipo, valor, data = item["tipo"], item["valor"], item["data"]
        if not isinstance(tipo, str) or not tipo.strip():
            raise ValueError("Tipo de transação inválido.")
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not isfinite(valor):
            raise ValueError("Valor de transação inválido.")
        date.fromisoformat(data)
        conta.transacoes.append(Transacao(tipo, valor, data))
    return conta


def carregar_dados(agencias=None, arquivo=None):
    """Lê o JSON e recria todos os objetos: Agencia -> Cliente -> Conta -> Transacao.
    Retorna a lista de agências; se uma lista
    for passada em `agencias`, ela é esvaziada e preenchida.
    Arquivo ausente resulta em lista vazia. Arquivo inválido ou ilegível interrompe a carga.
    """
    arquivo = arquivo or ARQUIVO_DADOS
    resultado = agencias if agencias is not None else []
    dados = _ler_json(arquivo)
    if dados is None:
        resultado.clear()
        return resultado

    # Carrega em uma lista temporária: um erro estrutural não destrói o estado anterior.
    novas_agencias = []
    for dados_agencia in dados:
        agencia = Agencia(dados_agencia["numero"], dados_agencia.get("nome", ""), dados_agencia.get("endereco", ""))
        agencia._registros_preservados = []

        for dados_cliente in dados_agencia.get("clientes", []):
            try:
                if not isinstance(dados_cliente, dict) or not isinstance(dados_cliente.get("contas", []), list):
                    raise ValueError("Cadastro de cliente inválido.")
                cliente = Cliente(dados_cliente["nome"], dados_cliente["cpf"],
                                  dados_cliente["telefone"], dados_cliente["email"])
            except (KeyError, ValueError, TypeError, AttributeError) as erro:
                print(f"Aviso: cliente ignorado na agência {agencia.numero} ({erro}); será mantido no arquivo.")
                agencia._registros_preservados.append(dados_cliente)
                continue

            cliente._contas_preservadas = []

            if not agencia.adicionar_cliente(cliente):
                agencia._registros_preservados.append(dados_cliente)  
                continue

            for dados_conta in dados_cliente.get("contas", []):
                try:
                    if not isinstance(dados_conta, dict):
                        raise ValueError("Conta inválida.")
                    conta = _criar_conta(dados_conta, agencia)
                    if conta is not None and not conta.numero:
                        raise ValueError("Número de conta vazio.")
                except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as erro:
                    print(f"Aviso: conta ignorada ({erro}); será mantida no arquivo.")
                    conta = None

                if conta is None or not agencia.adicionar_conta(cliente, conta):
                    cliente._contas_preservadas.append(dados_conta)
                    print(f"Aviso: conta não carregada na agência {agencia.numero}; registro preservado.")
                else:
                    cliente.historico.append(
                        HistoricoContaCliente(
                            conta.getSaldo,
                            conta.getSaldo,
                            conta.numero,
                            type(conta).__name__,
                            conta.transacoes
                        )
                    )

        novas_agencias.append(agencia)

    resultado[:] = novas_agencias
    return resultado


# objetos -> JSON (chamado UMA vez, quando o sistema encerra)
def _formatar_cpf(cpf):
    # O arquivo guarda o CPF como 000.000.000-00 já o Cliente guarda só os números
    if len(cpf) == 11 and cpf.isdigit():
        return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    return cpf


def _conta_para_dict(conta, agencia):
    dados = {
        "tipo": type(conta).__name__,
        "numero": conta.numero,
        "saldo": round(conta.getSaldo, 2),
        "agencia": agencia.numero,
    }
    transacoes = []
    if isinstance(conta, ContaPoupanca):
        dados["taxaRendimento"] = conta.taxa_rendimento

    elif isinstance(conta, ContaCorrente):
        dados["limiteChequeEspecial"] = getattr(conta, "_limiteChequeEspecial", 0.0)
        dados["tarifaMensal"] = getattr(conta, "_tarifaMensal", 0.0)
        dados["chavesPix"] = list(getattr(conta, "_chavesPix", []))
    for transacao in conta.transacoes:
        transacoes.append({
                    "tipo": transacao.getTipo,
                    "valor": transacao.getValor,
                    "data": transacao.getData
                })

    dados["transacoes"] = transacoes
    return dados


def _cliente_para_dict(cliente, agencia):
    contas = [_conta_para_dict(conta, agencia) for conta in getattr(cliente, "contas", [])]
    contas.extend(getattr(cliente, "_contas_preservadas", []))

    return {
        "nome": cliente.nome,
        "cpf": _formatar_cpf(cliente.cpf),
        "telefone": cliente.telefone,
        "email": cliente.email,
        "contas": contas,
    }


def _agencia_para_dict(agencia):
    clientes = [_cliente_para_dict(cliente, agencia) for cliente in agencia.listar_clientes()]
    clientes.extend(getattr(agencia, "_registros_preservados", []))

    return {
        "numero": agencia.numero,
        "nome": agencia.nome,
        "endereco": agencia.endereco,
        "clientes": clientes,
    }


def salvar_dados(agencias, arquivo=None):
    """Converte os objetos em dicionários e grava o JSON. Deve ser chamado só ao encerrar.
    `agencias` é a lista de agências. Se for uma Agencia só, apenas ela é atualizada
    no arquivo e as demais agências já gravadas são preservadas.
    """
    arquivo = arquivo or ARQUIVO_DADOS
    # Um arquivo inválido deve permanecer intacto, mesmo em um salvamento direto.
    dados_existentes = _ler_json(arquivo)

    if isinstance(agencias, Agencia):
        dados = dados_existentes if dados_existentes is not None else []
        novo = _agencia_para_dict(agencias)

        encontrada = False

        for i, existente in enumerate(dados):
            if not encontrada and str(existente.get("numero")) == agencias.numero:
                dados[i] = novo
                encontrada = True
                
        if not encontrada:
            dados.append(novo)
        
    else:
        dados = [_agencia_para_dict(agencia) for agencia in agencias]

    # Grava num arquivo temporário e troca: se der erro no meio, o JSON antigo continua intacto
    pasta = os.path.dirname(os.path.abspath(arquivo))
    permissao = stat.S_IMODE(os.stat(arquivo).st_mode) if os.path.exists(arquivo) else 0o644

    fd, caminho_tmp = tempfile.mkstemp(dir=pasta, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\r\n") as f:
            json.dump(dados, f, indent=2, ensure_ascii=False, allow_nan=False)
        os.chmod(caminho_tmp, permissao)
        os.replace(caminho_tmp, arquivo)
    except Exception:
        if os.path.exists(caminho_tmp):
            os.remove(caminho_tmp)
        raise


def carregar_dados_bancarios(nome_arquivo=ARQUIVO_DADOS):
    """Interface sugerida no notebook; retorna objetos Agencia."""
    return carregar_dados(arquivo=nome_arquivo)


def salvar_dados_bancarios(agencias, nome_arquivo=ARQUIVO_DADOS):
    """Interface sugerida no notebook; recebe todas as agências em memória."""
    return salvar_dados(agencias, arquivo=nome_arquivo)