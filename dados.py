import json
import os
import shutil
import stat
import tempfile

from agencias import Agencia
from clientes import Cliente
from contas import ContaCorrente, ContaPoupanca, Transacao, HistoricoContaCliente

ARQUIVO_DADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados_bancarios.json")

TIPO_CORRENTE = "ContaCorrente"
TIPO_POUPANCA = "ContaPoupanca"


# JSON -> objetos (chamado UMA vez, quando o sistema inicia)
def _ler_json(arquivo):
    """Devolve a lista de agências do arquivo, ou None se ele não existe ou não pode ser lido."""
    if not os.path.exists(arquivo):
        return None

    try:
        with open(arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)
        if not isinstance(dados, list):
            raise ValueError("a raiz do arquivo deveria ser uma lista de agências")
        return dados
    except (json.JSONDecodeError, ValueError) as erro:
        # Guarda uma cópia do arquivo ruim: o salvamento final vai sobrescrevê-lo
        copia = arquivo + ".corrompido"
        shutil.copy2(arquivo, copia)
        print(f"Aviso: {arquivo} não pôde ser lido ({erro}). Cópia guardada em {copia}. Iniciando vazio.")
        return None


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
        # O construtor da ContaCorrente ainda não recebe estes dados
        conta._limiteChequeEspecial = dados_conta.get("limiteChequeEspecial", conta._limiteChequeEspecial)
        conta._chavesPix = list(dados_conta.get("chavesPix", []))

    else:
        return None

    conta.agencia = agencia
    conta.transacoes = [
    Transacao(item["tipo"], item["valor"], item.get("data"))
    for item in dados_conta.get("transacoes", [])
]
    return conta


def carregar_dados(agencias=None, arquivo=None):
    """Lê o JSON e recria todos os objetos: Agencia -> Cliente -> Conta.
    Deve ser chamado só na inicialização. Retorna a lista de agências; se uma lista
    for passada em `agencias`, ela é esvaziada e preenchida.
    Arquivo ausente ou ilegível resulta em lista vazia (sem erro).
    """
    arquivo = arquivo or ARQUIVO_DADOS
    resultado = agencias if agencias is not None else []
    resultado.clear()

    dados = _ler_json(arquivo)
    if dados is None:
        return resultado

    for dados_agencia in dados:
        agencia = Agencia(dados_agencia["numero"], dados_agencia.get("nome", ""), dados_agencia.get("endereco", ""))
        agencia._registros_preservados = []

        for dados_cliente in dados_agencia.get("clientes", []):
            try:
                cliente = Cliente(dados_cliente["nome"], dados_cliente["cpf"],
                                  dados_cliente["telefone"], dados_cliente["email"])
            except (KeyError, ValueError, TypeError, AttributeError) as erro:
                print(f"Aviso: cliente ignorado na agência {agencia.numero} ({erro}); será mantido no arquivo.")
                agencia._registros_preservados.append(dados_cliente)
                continue

            cliente._contas_preservadas = []

            if not agencia.adicionar_cliente(cliente):
                agencia._registros_preservados.append(dados_cliente)  # CPF repetido na agência
                continue

            for dados_conta in dados_cliente.get("contas", []):
                try:
                    conta = _criar_conta(dados_conta, agencia)
                except (KeyError, ValueError, TypeError) as erro:
                    print(f"Aviso: conta ignorada ({erro}); será mantida no arquivo.")
                    conta = None

                if conta is None:
                    cliente._contas_preservadas.append(dados_conta)
                elif cliente.adicionar_conta(conta):
                    cliente.historico.append(
                        HistoricoContaCliente(
                            conta.getSaldo,
                            conta.getSaldo,
                            conta.numero,
                            type(conta).__name__,
                            conta.transacoes
                        )
                    )

        resultado.append(agencia)

    return resultado


# objetos -> JSON (chamado UMA vez, quando o sistema encerra)
def _formatar_cpf(cpf):
    # O arquivo guarda o CPF como 000.000.000-00; o Cliente guarda só os números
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

    if isinstance(agencias, Agencia):
        dados = list(_ler_json(arquivo) or [])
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
            json.dump(dados, f, indent=2, ensure_ascii=False)
        os.chmod(caminho_tmp, permissao)
        os.replace(caminho_tmp, arquivo)
    except Exception:
        if os.path.exists(caminho_tmp):
            os.remove(caminho_tmp)
        raise