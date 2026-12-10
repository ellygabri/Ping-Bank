import atexit
from datetime import datetime
from functools import wraps
from secrets import token_hex, token_urlsafe
from threading import Lock
from time import monotonic
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from plotly.offline import get_plotlyjs
from dados import carregar_dados, salvar_dados
from relatorio import AnaliseConta, ResumoBancario, distribuicao_saldos
from graficos import grafico_evolucao, grafico_movimentacao, grafico_patrimonio
from clientes import Cliente, normalizar_cpf
from agencias import Agencia, encontrar_agencia
from contas import ContaCorrente, ContaPoupanca, HistoricoContaCliente
import signal
import sys

app = Flask(__name__)
app.secret_key = token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# A trava impede que duas confirmações consumam a mesma proposta.
trava_operacoes = Lock()
pix_pendentes = {}
comprovantes_pix = {}

# Estado do banco em memória. O JSON é lido UMA vez, em iniciar_sistema(), e gravado
# UMA vez, quando o programa encerra. As rotas só trabalham com estes objetos.
agencias = []   # todas as agências do arquivo
agencia = None  # agência ativa: é com ela que as telas trabalham


def iniciar_sistema(numero_agencia = None, arquivo = None, registrar_saida = True):
    global agencia

    carregar_dados(agencias, arquivo)

    # Sem arquivo (ou arquivo vazio) o sistema começa com uma agência em branco
    if len(agencias) == 0:
        agencias.append(Agencia("0001", "Agência PING BANK"))

    agencia = None
    if numero_agencia:
        agencia = encontrar_agencia(agencias, numero_agencia)
    if agencia is None:
        agencia = agencias[0]

    if registrar_saida:
        atexit.register(salvar_dados, agencias, arquivo)


#Página inicial
@app.route("/")

def inicio():

    return render_template("inicio.html")

# Formata os valores dos relatórios em reais.
@app.template_filter("moeda")
def formatar_moeda(valor):
    inteiro, centavos = f"{valor:,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"


# Aplica a máscara somente ao CPF exibido na página.
@app.template_filter("cpf")
def formatar_cpf(cpf):
    digitos = normalizar_cpf(cpf)
    if len(digitos) == 11 and digitos.isascii() and digitos.isdigit():
        return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"
    return cpf


# Página do Dashboard
@app.route("/dashboard")
def dashboard():
    agencia_selecionada = agencia
    resumo = ResumoBancario(agencia_selecionada)
    return render_template("dashboard.html", resumo=resumo, agencia=agencia_selecionada)


# Página para listar clientes
@app.route("/clientes")
def pagina_clientes():

    lista_clientes = agencia.listar_clientes()

    lista_clientes = sorted(lista_clientes, key=lambda cliente: cliente.nome.lower())

    mensagem = request.args.get("mensagem", "")

    return render_template("clientes.html", clientes=lista_clientes, mensagem=mensagem)

# Página para cadastrar cliente
@app.route("/clientes/cadastrar", methods=["GET", "POST"])
def cadastrar_cliente_w():

    mensagem = ""

    if request.method == "POST":

        nome = request.form.get("nome", "")
        cpf = request.form.get("cpf", "")
        telefone = request.form.get("telefone", "")
        email = request.form.get("email", "")

        try:
            cliente = Cliente(nome, cpf, telefone, email)

            cpf_cadastrado = any(
                outra_agencia.buscar_cliente(cliente.cpf) is not None
                for outra_agencia in agencias
            )

            if cpf_cadastrado or not agencia.adicionar_cliente(cliente):
                mensagem = "Já existe um cliente com esse CPF no banco."

            else:
                return redirect(url_for("pagina_clientes", mensagem="Cliente cadastrado com sucesso."))

        except ValueError as erro:
            mensagem = str(erro)

    return render_template("cadastrar_cliente.html", mensagem=mensagem)

# Página para procurar cliente
@app.route("/clientes/procurar", methods=["GET", "POST"])
def procurar_cliente_w():

    cliente = None
    mensagem = ""

    if request.method == "POST":

        cpf = request.form.get("cpf", "")

        cliente = agencia.buscar_cliente(cpf)

        if cliente is None:
            mensagem = "Cliente não encontrado."

    return render_template("procurar_cliente.html", cliente=cliente, mensagem=mensagem)

# Página para editar cliente
@app.route("/clientes/editar/<cpf>", methods=["GET", "POST"])
def editar_cliente_w(cpf):

    cliente = agencia.buscar_cliente(cpf)

    if cliente is None:
        return redirect(url_for("pagina_clientes", mensagem="Cliente não encontrado."))

    mensagem = ""

    if request.method == "POST":

        nome = request.form.get("nome", "")
        telefone = request.form.get("telefone", "")
        email = request.form.get("email", "")

        try:
            cliente.atualizar_cadastro(nome, telefone, email)
            
            return redirect(url_for("pagina_clientes", mensagem="Cliente alterado com sucesso."))
        except ValueError as erro:
            mensagem = str(erro)

    return render_template("editar_cliente.html", cliente=cliente, mensagem=mensagem)

# Página para excluir cliente
@app.route("/clientes/excluir/<cpf>", methods=["POST"])
def excluir_cliente_w(cpf):

    resultado = agencia.remover_cliente(cpf)

    if resultado == -1:
        mensagem = "Cliente não encontrado."
    elif resultado == 0:
        mensagem = " O cliente ainda possui uma conta."
    else:
        mensagem = "Cliente excluído com sucesso."
    
    return redirect(url_for("pagina_clientes", mensagem=mensagem))

# Página da agência ativa (e troca de agência)
@app.route("/agencia")
def pagina_agencia():
    lista_agencias = sorted(agencias, key = lambda ag: ag.numero)
    mensagem = request.args.get("mensagem", "")

    return render_template(
        "agencias.html",
        agencia = agencia,
        agencias = lista_agencias,
        quantidade_clientes = len(agencia.listar_clientes()),
        quantidade_contas = agencia.quantidade_contas(),
        montante = agencia.montante(),
        mensagem = mensagem
    )

# Seleciona qual agência o sistema vai usar
@app.route("/agencia/selecionar", methods = ["POST"])
def selecionar_agencia_w():
    global agencia

    escolhida = encontrar_agencia(agencias, request.form["num_agencia"])

    if escolhida is None:
        mensagem = "Agência não encontrada."
    else:
        agencia = escolhida
        mensagem = f"Agência {escolhida.numero} selecionada."

    return redirect(url_for("pagina_agencia", mensagem = mensagem))


#Página para listar contas
@app.route("/contas")
def pagina_contas():
    lista_contas = agencia.listar_contas()
    mensagem = request.args.get("mensagem", "")
    return render_template("contas.html", contas=lista_contas, mensagem=mensagem, agencia=agencia)


#Página para cadastrar conta
@app.route("/contas/cadastrar", methods=["GET", "POST"])
def cadastrar_conta_w():
    mensagem = ""

    if request.method == "POST":
        with trava_operacoes:
            cpf = request.form.get("cpf", "")
            cliente = agencia.buscar_cliente(cpf)

            if cliente is None:
                mensagem = "Cliente não encontrado."
            else:
                try:
                    saldo = _converter_valor(request.form.get("saldo", ""), "saldo inicial")
                    tipo_conta = request.form.get("tipo_conta", "")
                    numero = agencia.proximo_numero_conta(agencias)

                    if tipo_conta == "1":
                        tarifa = _converter_valor(request.form.get("tarifa") or "0", "tarifa mensal")
                        conta = ContaCorrente(numero, saldo, tarifa)
                    elif tipo_conta == "2":
                        conta = ContaPoupanca(numero, saldo)
                    else:
                        raise ValueError("Tipo de conta inválido.")

                    if agencia.adicionar_conta(cliente, conta):
                        cliente.historico.append(
                            HistoricoContaCliente(
                                conta.getSaldo,
                                conta.getSaldo,
                                conta.numero,
                                type(conta).__name__,
                                conta.transacoes
                            )
                        )
                        return redirect(url_for("pagina_contas", mensagem="Conta cadastrada com sucesso."))
                    mensagem = "Já existe uma conta com esse número."
                except ValueError as erro:
                    mensagem = str(erro)

    return render_template("cadastrar_conta.html", mensagem=mensagem, agencia=agencia)


#Página para procurar conta
@app.route("/contas/procurar", methods=["GET", "POST"])
def procurar_conta_w():
    conta = None
    titular = None
    mensagem = ""

    if request.method == "POST":
        num_conta = request.form.get("num_conta", "").strip()
        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form.get("cpf", "").strip()):
            mensagem = "CPF não autorizado."
            conta = None
            titular = None

    return render_template("procurar_conta.html", conta=conta, titular=titular, mensagem=mensagem, agencia=agencia)


#Página para listar contas de um cliente
@app.route("/contas/cliente", methods=["GET", "POST"])
def contas_cliente_w():
    contas_cliente = []
    cliente = None
    mensagem = ""

    if request.method == "POST":
        cliente = agencia.buscar_cliente(request.form.get("cpf", ""))
        if cliente is None:
            mensagem = "Cliente não encontrado."
        else:
            contas_cliente = cliente.get_contas()
            if not contas_cliente:
                mensagem = "O cliente não possui contas."

    return render_template("contas_cliente.html", contas=contas_cliente, cliente=cliente, mensagem=mensagem, agencia=agencia)


#Página para listar contas com saldo positivo
@app.route("/contas/positivas")
def contas_positivas_w():
    contas_positivas = agencia.listar_contas_positivas()
    return render_template("contas_positivas.html", contas=contas_positivas, agencia=agencia)


#Página para excluir conta
@app.route("/contas/excluir", methods=["GET", "POST"])
def excluir_conta_w():
    mensagem = ""

    if request.method == "POST":
        with trava_operacoes:
            num_conta = request.form.get("num_conta", "").strip()
            conta = agencia.buscar_conta(num_conta)
            titular = agencia.buscar_cliente_da_conta(num_conta)

            if conta is None:
                mensagem = "Conta não encontrada."
            elif titular is None or titular.cpf != normalizar_cpf(request.form.get("cpf", "").strip()):
                mensagem = "CPF não autorizado."
            elif conta.getSaldo != 0:
                mensagem = "A conta precisa estar com saldo zero."
            elif titular.remover_conta(num_conta):
                return redirect(url_for("pagina_contas", mensagem="Conta excluída com sucesso."))
            else:
                mensagem = "Não foi possível excluir a conta."

    return render_template("excluir_conta.html", mensagem=mensagem, agencia=agencia)


# Verifica o vínculo atual em memória antes de operar sobre uma conta.
def _titular_da_conta(conta):
    if conta is None or conta.agencia not in agencias:
        return None
    titular = conta.agencia.buscar_cliente_da_conta(conta.numero)
    if titular is None or titular._agencia is not conta.agencia or conta._titular is not titular:
        return None
    return titular


@app.route("/operacoes/conta", methods=["GET", "POST"])
def selecionar_conta():
    mensagem = ""
    contas = []
    if request.method == "POST":
        with trava_operacoes:
            acao = request.form.get("acao")
            if acao == "selecionar":
                unidade = encontrar_agencia(agencias, request.form.get("agencia", ""))
                conta = unidade.buscar_conta(request.form.get("numero", "")) if unidade else None
                if _titular_da_conta(conta) is not None:
                    pix_pendentes.pop(session.get("visitante_pix"), None)
                    session["conta_ativa"] = [unidade.numero, conta.numero]
                    return redirect(url_for("pagina_operacoes"), code=303)
                mensagem = "Conta indisponível para seleção."
            elif acao == "cpf":
                cpf = request.form.get("cpf", "")
                cliente_encontrado = False
                for unidade in agencias:
                    cliente = unidade.buscar_cliente(cpf)
                    if cliente is not None:
                        cliente_encontrado = True
                        contas.extend(conta for conta in cliente.get_contas() if _titular_da_conta(conta) is cliente)
                if not contas:
                    mensagem = "O cliente não possui contas disponíveis." if cliente_encontrado else "Cliente não encontrado."
            elif acao == "numero":
                for unidade in agencias:
                    conta = unidade.buscar_conta(request.form.get("numero", ""))
                    if _titular_da_conta(conta) is not None:
                        contas.append(conta)
                if not contas:
                    mensagem = "Conta não encontrada."
    return render_template("selecionar_conta.html", contas=contas, mensagem=mensagem)


# A sessão guarda só a referência. A conta e o titular vêm do banco em memória.
def exigir_conta(funcao):
    @wraps(funcao)
    def executar(*args, **kwargs):
        with trava_operacoes:
            referencia = session.get("conta_ativa")
            unidade = encontrar_agencia(agencias, referencia[0]) if referencia else None
            conta = unidade.buscar_conta(referencia[1]) if unidade else None
            titular = _titular_da_conta(conta)
            if titular is None:
                session.pop("conta_ativa", None)
                pix_pendentes.pop(session.get("visitante_pix"), None)
                return redirect(url_for("selecionar_conta"), code=303)
            g.conta_ativa = conta
            g.titular_ativo = titular
            return funcao(*args, **kwargs)
    return executar


@app.route("/operacoes")
@exigir_conta
def pagina_operacoes():
    return render_template("operacoes.html")


@app.route("/operacoes/saldo")
@exigir_conta
def consultar_saldo_w():
    return render_template("consultar_saldo.html", saldo=g.conta_ativa.getSaldo)


# Converte o valor do formulário para apresentar uma mensagem em português.
def _converter_valor(valor, campo):
    try:
        return float(valor)
    except ValueError:
        raise ValueError(f"Informe um valor numérico para {campo}.") from None


@app.route("/operacoes/deposito", methods=["GET", "POST"])
@exigir_conta
def deposito_w():
    mensagem = ""
    if request.method == "POST":
        try:
            valor = _converter_valor(request.form.get("valor", ""), "o depósito")
            g.conta_ativa.depositar(valor)
            mensagem = "Depósito realizado com sucesso."
        except ValueError as erro:
            mensagem = str(erro)
    return render_template("deposito.html", mensagem=mensagem)


@app.route("/operacoes/saque", methods=["GET", "POST"])
@exigir_conta
def saque_w():
    mensagem = ""
    if request.method == "POST":
        try:
            valor = _converter_valor(request.form.get("valor", ""), "o saque")
            if g.conta_ativa.sacar(valor):
                mensagem = "Saque realizado com sucesso."
            else:
                mensagem = "Valor inválido ou saldo insuficiente."
        except ValueError as erro:
            mensagem = str(erro)
    return render_template("saque.html", mensagem=mensagem)


def _contas_com_chave_pix(chave_pix):
    return [
        conta
        for unidade in agencias
        for conta in unidade.listar_contas()
        if isinstance(conta, ContaCorrente) and conta.possuiChavePix(chave_pix)
    ]


def _destino_pix(chave, valor):
    if not chave:
        raise ValueError("Informe a chave Pix da conta de destino.")
    destinos = _contas_com_chave_pix(chave)
    if not destinos:
        raise ValueError("Chave Pix não encontrada.")
    if len(destinos) > 1:
        raise ValueError("A chave Pix está cadastrada em mais de uma conta.")
    destino = destinos[0]
    titular = _titular_da_conta(destino)
    if titular is None:
        raise ValueError("Conta de destino indisponível.")
    if not g.conta_ativa.validar_transferencia(valor, destino):
        raise ValueError("Saldo insuficiente.")
    return destino, titular


# A proposta e o comprovante ficam no servidor e expiram em memória.
def _limpar_pix_expirados():
    agora = monotonic()
    for registros in (pix_pendentes, comprovantes_pix):
        for visitante in list(registros):
            if registros[visitante]["expira"] <= agora:
                del registros[visitante]


def _mascarar_referencia(valor):
    if len(valor) <= 4:
        return "****"
    return f"****{valor[-4:]}"


def _dados_visiveis_pix(proposta):
    return {
        "valor": proposta["valor"],
        "origem": proposta["titular_origem"].nome,
        "conta_origem": _mascarar_referencia(proposta["origem"].numero),
        "agencia_origem": proposta["origem"].agencia.numero,
        "destinatario": proposta["titular_destino"].nome,
        "cpf_destino": "***.***.***-" + proposta["titular_destino"].cpf[-2:],
        "chave": _mascarar_referencia(proposta["chave"]),
    }


def _preparar_pix():
    _limpar_pix_expirados()
    visitante = session.get("visitante_pix")
    if visitante is None:
        visitante = token_urlsafe()
        session["visitante_pix"] = visitante
    pix_pendentes.pop(visitante, None)
    chave = request.form.get("chave_pix", "").strip()
    valor = _converter_valor(request.form.get("valor", ""), "o Pix")
    destino, titular = _destino_pix(chave, valor)
    proposta = {
        "codigo": token_urlsafe(), "expira": monotonic() + 600,
        "origem": g.conta_ativa, "titular_origem": g.titular_ativo,
        "destino": destino, "titular_destino": titular, "valor": valor, "chave": chave,
    }
    pix_pendentes[visitante] = proposta
    return proposta


@app.route("/operacoes/transferencia", methods=["GET", "POST"])
@exigir_conta
def transferencia_w():
    mensagem = ""
    modo = request.values.get("modo", "transferencia")
    if modo not in {"transferencia", "pix"}:
        mensagem = "Modo de transferência inválido."
        modo = "transferencia"
    elif request.method == "POST":
        try:
            if modo == "pix":
                proposta = _preparar_pix()
                return render_template("confirmar_pix.html", pix=_dados_visiveis_pix(proposta),
                                       codigo=proposta["codigo"]), {"Cache-Control": "no-store"}

            unidade = encontrar_agencia(agencias, request.form.get("agencia_destino", ""))
            if unidade is None:
                raise ValueError("Agência de destino não encontrada.")
            destino = unidade.buscar_conta(request.form.get("conta_destino", ""))
            if _titular_da_conta(destino) is None:
                raise ValueError("Conta de destino não encontrada.")
            valor = _converter_valor(request.form.get("valor", ""), "a transferência")
            if g.conta_ativa.transferencia(valor, destino):
                mensagem = "Transferência realizada com sucesso."
            else:
                mensagem = "Saldo insuficiente."
        except ValueError as erro:
            mensagem = str(erro)

    return render_template("transferencia.html", mensagem=mensagem, agencias=agencias, modo=modo)


@app.route("/operacoes/pix/confirmar", methods=["POST"])
@exigir_conta
def confirmar_pix():
    _limpar_pix_expirados()
    visitante = session.get("visitante_pix")
    proposta = pix_pendentes.get(visitante)
    proximo = url_for("transferencia_w", modo="pix")
    if proposta is None or request.form.get("codigo") != proposta["codigo"]:
        flash("A confirmação do Pix expirou ou já foi utilizada.")
    else:
        acao = request.form.get("acao")
        if acao in {"confirmar", "cancelar"}:
            # Consome o código antes da execução, dentro da trava das operações.
            del pix_pendentes[visitante]
        if acao == "cancelar":
            flash("Pix cancelado.")
        elif acao == "confirmar":
            try:
                if g.conta_ativa is not proposta["origem"] or g.titular_ativo is not proposta["titular_origem"]:
                    raise ValueError("A conta de origem mudou. Inicie outro Pix.")
                destino, titular = _destino_pix(proposta["chave"], proposta["valor"])
                if destino is not proposta["destino"] or titular is not proposta["titular_destino"]:
                    raise ValueError("O destinatário mudou. Confira os dados e inicie outro Pix.")
                if not g.conta_ativa.transferencia_pix(proposta["valor"], destino):
                    raise ValueError("Saldo insuficiente.")
                instante = datetime.now().astimezone()
                comprovante = _dados_visiveis_pix(proposta)
                comprovante.update(
                    identificador="DEMO-" + token_hex(8).upper(),
                    horario=instante.strftime("%d/%m/%Y às %H:%M:%S %z"),
                    expira=monotonic() + 1800,
                )
                comprovantes_pix[visitante] = comprovante
                proximo = url_for("comprovante_pix", identificador=comprovante["identificador"])
            except ValueError as erro:
                flash(str(erro))
        else:
            flash("Escolha confirmar ou cancelar o Pix.")
    return redirect(proximo, code=303)


@app.route("/operacoes/pix/comprovante/<identificador>")
def comprovante_pix(identificador):
    with trava_operacoes:
        _limpar_pix_expirados()
        comprovante = comprovantes_pix.get(session.get("visitante_pix"))
        if comprovante is None or comprovante["identificador"] != identificador:
            abort(404)
        return render_template("comprovante_pix.html", pix=comprovante), {"Cache-Control": "no-store"}


@app.route("/operacoes/extrato")
@exigir_conta
def extrato_w():
    conta = g.conta_ativa
    extrato = conta.emitirExtrato() if isinstance(conta, ContaCorrente) else conta.transacoes
    return render_template("extrato.html", extrato=extrato)


@app.route("/operacoes/corrente", methods=["GET", "POST"])
@exigir_conta
def corrente_w():
    mensagem = ""
    conta = g.conta_ativa

    if not isinstance(conta, ContaCorrente):
        mensagem = "A conta selecionada não é corrente."
    elif request.method == "POST":
        try:
            acao = request.form.get("acao")
            if acao == "tarifa":
                conta.cobrarTarifaMensal()
                mensagem = "Tarifa mensal processada."
            elif acao == "pix":
                chave = request.form.get("chave", "").strip()
                if _contas_com_chave_pix(chave):
                    mensagem = "A chave Pix já está cadastrada no banco."
                elif conta.cadastrarChavePix(chave):
                    mensagem = "Chave Pix cadastrada com sucesso."
                else:
                    mensagem = "Chave Pix inválida."
            elif acao == "extrato":
                return redirect(url_for("extrato_w"), code=303)
            else:
                mensagem = "Operação inválida."
        except ValueError as erro:
            mensagem = str(erro)

    return render_template("corrente.html", mensagem=mensagem,
                           conta_corrente=isinstance(conta, ContaCorrente))


@app.route("/operacoes/poupanca", methods=["GET", "POST"])
@exigir_conta
def poupanca_w():
    mensagem = ""
    resultado = None
    conta = g.conta_ativa

    if not isinstance(conta, ContaPoupanca):
        mensagem = "A conta selecionada não é poupança."
    elif request.method == "POST":
        acao = request.form.get("acao", "rendimento")
        try:
            meses = int(request.form.get("meses_decorridos", ""))
        except ValueError:
            meses = 0
        try:
            if acao == "resgate":
                valor = conta.resgate_total()
                mensagem = "Resgate total realizado."
            elif acao == "projecao":
                valor = conta.consultar_projecao_rendimento(meses)
                mensagem = "Projeção calculada (o saldo não foi alterado)."
            elif acao == "rendimento":
                valor = conta.aplicar_rendimento(meses)
                mensagem = "Rendimento aplicado com sucesso."
            else:
                raise ValueError("Operação inválida.")
            resultado = {"acao": acao, "valor": valor, "saldo": conta.getSaldo}
        except ValueError as erro:
            mensagem = str(erro)

    # Mantém a listagem da agência vinculada à conta ativa.
    contas_poupanca = []
    for cliente in conta.agencia.listar_clientes():
        for poupanca in cliente.get_contas():
            if isinstance(poupanca, ContaPoupanca):
                contas_poupanca.append({
                    "numero": poupanca.numero,
                    "titular": cliente.nome,
                    "cpf": cliente.cpf,
                    "saldo": poupanca.getSaldo,
                    "taxa": poupanca.taxa_rendimento * 100,
                })
    contas_poupanca.sort(key=lambda item: (item["titular"].lower(), item["numero"]))
    return render_template("poupanca.html", agencia=conta.agencia, mensagem=mensagem,
                           resultado=resultado, contas_poupanca=contas_poupanca,
                           conta_poupanca=isinstance(conta, ContaPoupanca))

@app.route("/relatorios")

def pagina_relatorios():
    
    return render_template("relatorios.html")

@app.route("/relatorios/banco")

def relatorio_banco_w():
    resumo = ResumoBancario(agencias)

    return render_template("relatorio_banco.html", resumo=resumo)

@app.route("/relatorios/analises", methods=["GET", "POST"])
def analises_financeiras():
    agencia_selecionada = agencia
    cpf = request.form.get("cpf", "")
    numero_conta = request.form.get("numero_conta", "").strip()
    cliente = None
    conta = None
    patrimonio = []
    analise = None
    pizza = barras = linha = None
    mensagem = ""

    if request.method == "POST":
        cliente = agencia_selecionada.buscar_cliente(cpf)
        if cliente is None:
            mensagem = "Cliente não encontrado na agência selecionada."
        else:
            patrimonio = distribuicao_saldos(cliente)
            pizza = grafico_patrimonio(patrimonio)
            contas = cliente.get_contas()
            if contas:
                if numero_conta:
                    conta = next((item for item in contas if item.numero == numero_conta), None)
                else:
                    conta = contas[0]

                if conta is None:
                    mensagem = "A conta informada não pertence ao cliente."
                else:
                    analise = AnaliseConta(conta)
                    barras = grafico_movimentacao(analise)
                    linha = grafico_evolucao(analise)

    return render_template(
        "analises_financeiras.html", agencia=agencia_selecionada, cpf=cpf,
        cliente=cliente, conta=conta, patrimonio=patrimonio, analise=analise,
        pizza=pizza, barras=barras, linha=linha, mensagem=mensagem,
    )

# Serve a versão do Plotly instalada com a aplicação.
@app.route("/relatorios/plotly.js")
def biblioteca_plotly():
    return app.response_class(get_plotlyjs(), mimetype="application/javascript")

# Encerra o processo normalmente para permitir o salvamento dos dados.
def encerrar(sinal, quadro):
    sys.exit(0)

# Inicializa o banco e executa o servidor Flask.
def executar_sistema():
    iniciar_sistema()

    signal.signal(signal.SIGTERM, encerrar)

    app.run(debug=True, use_reloader=False)

if __name__ == "__main__":
    executar_sistema()