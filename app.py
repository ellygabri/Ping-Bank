import atexit

from flask import Flask, render_template, request, redirect, url_for
from dados import carregar_dados, salvar_dados
from relatorio import ResumoBancario
from clientes import Cliente, normalizar_cpf
from agencias import Agencia, encontrar_agencia
from contas import ContaCorrente, ContaPoupanca, HistoricoContaCliente
import signal
import sys

app = Flask(__name__)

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

# Página do Dashboard
@app.route("/dashboard")
def dashboard():

    clientes = agencia.listar_clientes()
    contas = []

    for cliente in clientes:
        for conta in cliente.get_contas():
            contas.append(conta)

    quantidade_clientes = len(clientes)
    quantidade_contas = len(contas)

    montante_total = 0.0

    quantidade_corrente = 0
    quantidade_poupanca = 0

    montante_corrente = 0.0
    montante_poupanca = 0.0

    maior_saldo = 0.0
    menor_saldo = 0.0
    saldo_medio = 0.0

    for conta in contas:

        saldo = conta.getSaldo
        montante_total += saldo

        if isinstance(conta, ContaCorrente):
            quantidade_corrente += 1
            montante_corrente += saldo

        elif isinstance(conta, ContaPoupanca):
            quantidade_poupanca += 1
            montante_poupanca += saldo

    if len(contas) > 0:

        maior_saldo = contas[0].getSaldo
        menor_saldo = contas[0].getSaldo

        for conta in contas:

            if conta.getSaldo > maior_saldo:
                maior_saldo = conta.getSaldo

            if conta.getSaldo < menor_saldo:
                menor_saldo = conta.getSaldo

        saldo_medio = montante_total / len(contas)

    return render_template("dashboard.html",
        quantidade_clientes = quantidade_clientes,
        quantidade_contas = quantidade_contas,
        montante_total = montante_total,
        maior_saldo = maior_saldo,
        menor_saldo = menor_saldo,
        saldo_medio = saldo_medio,
        quantidade_corrente = quantidade_corrente,
        quantidade_poupanca = quantidade_poupanca,
        montante_corrente = montante_corrente,
        montante_poupanca = montante_poupanca
    )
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

        nome = request.form["nome"]
        cpf = request.form["cpf"]
        telefone = request.form["telefone"]
        email = request.form["email"]

        try:
            cliente = Cliente(nome, cpf, telefone, email)

            resultado = agencia.adicionar_cliente(cliente)

            if resultado == False:
                mensagem = "Já existe um cliente com esse CPF."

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

        cpf = request.form["cpf"]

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

        nome = request.form["nome"]
        telefone = request.form["telefone"]
        email = request.form["email"]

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
        cpf = request.form["cpf"]
        cliente = agencia.buscar_cliente(cpf)

        if cliente is None:
            mensagem = "Cliente não encontrado."
        else:
            try:
                saldo = float(request.form["saldo"])
                tipo_conta = request.form["tipo_conta"]
                numero = agencia.proximo_numero_conta(agencias)

                if tipo_conta == "1":
                    tarifa = float(request.form.get("tarifa", "0") or "0")
                    conta = ContaCorrente(numero, saldo, tarifa, agencia)
                elif tipo_conta == "2":
                    conta = ContaPoupanca(numero, saldo, agencia=agencia)
                else:
                    raise ValueError("Tipo de conta inválido.")

                if cliente.adicionar_conta(conta):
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
        num_conta = request.form["num_conta"].strip()
        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form["cpf"].strip()):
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
        cliente = agencia.buscar_cliente(request.form["cpf"])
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
        num_conta = request.form["num_conta"].strip()
        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form["cpf"].strip()):
            mensagem = "CPF não autorizado."
        elif conta.getSaldo != 0:
            mensagem = "A conta precisa estar com saldo zero."
        elif titular.remover_conta(num_conta):
            return redirect(url_for("pagina_contas", mensagem="Conta excluída com sucesso."))
        else:
            mensagem = "Não foi possível excluir a conta."

    return render_template("excluir_conta.html", mensagem=mensagem, agencia=agencia)


#Página principal das operações bancárias
@app.route("/operacoes")
def pagina_operacoes():
    return render_template("operacoes.html")


#Página para consultar saldo
@app.route("/operacoes/saldo", methods=["GET", "POST"])
def consultar_saldo_w():
    saldo = None
    mensagem = ""

    if request.method == "POST":
        conta = agencia.buscar_conta(request.form["num_conta"])
        if conta is None:
            mensagem = "Conta não encontrada."
        else:
            saldo = conta.getSaldo

    return render_template("consultar_saldo.html", saldo=saldo, mensagem=mensagem, agencia=agencia)


#Página para realizar depósito
@app.route("/operacoes/deposito", methods=["GET", "POST"])
def deposito_w():
    mensagem = ""

    if request.method == "POST":
        conta = agencia.buscar_conta(request.form["num_conta"])
        if conta is None:
            mensagem = "Conta não encontrada."
        else:
            try:
                valor = float(request.form["valor"])
                conta.depositar(valor)
                mensagem = "Depósito realizado com sucesso."
            except ValueError as erro:
                mensagem = str(erro)

    return render_template("deposito.html", mensagem=mensagem, agencia=agencia)


#Página para realizar saque
@app.route("/operacoes/saque", methods=["GET", "POST"])
def saque_w():
    mensagem = ""

    if request.method == "POST":
        num_conta = request.form["num_conta"].strip()
        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form["cpf"].strip()):
            mensagem = "CPF não autorizado."
        else:
            try:
                valor = float(request.form["valor"])
                if conta.sacar(valor):
                    mensagem = "Saque realizado com sucesso."
                else:
                    mensagem = "Valor inválido ou saldo insuficiente."
            except ValueError as erro:
                mensagem = str(erro)

    return render_template("saque.html", mensagem=mensagem, agencia=agencia)


#Página para realizar transferência
@app.route("/operacoes/transferencia", methods=["GET", "POST"])
def transferencia_w():
    mensagem = ""
    modo = (
        request.form.get("modo", "transferencia")
        if request.method == "POST"
        else request.args.get("modo", "transferencia")
    )

    if modo not in {"transferencia", "pix"}:
        mensagem = "Modo de transferência inválido."
        modo = "transferencia"
    elif request.method == "POST" and modo == "pix":
        num_origem = request.form.get("conta_origem", "").strip()
        chave_pix = request.form.get("chave_pix", "").strip()
        origem = agencia.buscar_conta(num_origem)

        if origem is None:
            mensagem = "Conta de origem não encontrada."
        elif not chave_pix:
            mensagem = "Informe a chave Pix da conta de destino."
        else:
            destinos = [
                conta
                for ag in agencias
                for conta in ag.listar_contas()
                if isinstance(conta, ContaCorrente)
                and conta.possuiChavePix(chave_pix)
            ]

            if not destinos:
                mensagem = "Chave Pix não encontrada."
            elif len(destinos) > 1:
                mensagem = "A chave Pix está cadastrada em mais de uma conta."
            else:
                try:
                    valor = float(request.form.get("valor", ""))
                    if origem.transferencia_pix(valor, destinos[0]):
                        mensagem = "Pix realizado com sucesso."
                    else:
                        mensagem = "Saldo insuficiente."
                except ValueError as erro:
                    mensagem = str(erro)
    elif request.method == "POST":
        num_origem = request.form["conta_origem"].strip()
        num_destino = request.form["conta_destino"].strip()
        agencia_destino = encontrar_agencia(agencias, request.form["agencia_destino"])
        origem = agencia.buscar_conta(num_origem)
        titular = agencia.buscar_cliente_da_conta(num_origem)

        if origem is None:
            mensagem = "Conta de origem não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form["cpf"].strip()):
            mensagem = "CPF não autorizado."
        elif agencia_destino is None:
            mensagem = "Agência de destino não encontrada."
        else:
            destino = agencia_destino.buscar_conta(num_destino)
            if destino is None:
                mensagem = "Conta de destino não encontrada."
            else:
                try:
                    valor = float(request.form["valor"])
                    if origem.transferencia(valor, destino):
                        mensagem = "Transferência realizada com sucesso."
                    else:
                        mensagem = "Saldo insuficiente."
                except ValueError as erro:
                    mensagem = str(erro)

    return render_template(
        "transferencia.html",
        mensagem=mensagem,
        agencia=agencia,
        agencias=agencias,
        modo=modo,
    )


#Página da conta corrente: tarifa, extrato e chave Pix
@app.route("/operacoes/corrente", methods=["GET", "POST"])
def corrente_w():
    mensagem = ""
    extrato = None

    if request.method == "POST":
        num_conta = request.form["num_conta"].strip()
        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)
        acao = request.form["acao"]

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(request.form["cpf"].strip()):
            mensagem = "CPF não autorizado."
        elif not isinstance(conta, ContaCorrente):
            mensagem = "A conta informada não é corrente."
        else:
            try:
                if acao == "tarifa":
                    conta.cobrarTarifaMensal()
                    mensagem = "Tarifa mensal processada."
                elif acao == "pix":
                    if conta.cadastrarChavePix(request.form.get("chave", "")):
                        mensagem = "Chave Pix cadastrada com sucesso."
                    else:
                        mensagem = "Chave inválida ou já cadastrada nesta conta."
                elif acao == "extrato":
                    extrato = conta.emitirExtrato()
                else:
                    mensagem = "Operação inválida."
            except ValueError as erro:
                mensagem = str(erro)

    return render_template("corrente.html", mensagem=mensagem, extrato=extrato, agencia=agencia)


#Página da poupança: rendimento, projeção de rendimento e resgate total
@app.route("/operacoes/poupanca", methods = ["GET", "POST"])
def poupanca_w():
    mensagem = ""
    resultado = None

    if request.method == "POST":
        num_conta = request.form["num_conta"].strip()
        cpf = request.form["cpf"].strip()
        acao = request.form.get("acao", "rendimento")

        try:
            meses = int(request.form.get("meses_decorridos", ""))
        except ValueError:
            meses = 0

        conta = agencia.buscar_conta(num_conta)
        titular = agencia.buscar_cliente_da_conta(num_conta)

        if conta is None:
            mensagem = "Conta não encontrada."
        elif titular is None or titular.cpf != normalizar_cpf(cpf):
            mensagem = "CPF não autorizado."
        elif not isinstance(conta, ContaPoupanca):
            mensagem = "A conta informada não é poupança."
        else:
            try:
                if acao == "resgate":
                    valor = conta.resgate_total()
                    mensagem = "Resgate total realizado."
                elif acao == "projecao":
                    valor = conta.consultar_projecao_rendimento(meses)
                    mensagem = "Projeção calculada (o saldo não foi alterado)."
                else:
                    valor = conta.aplicar_rendimento(meses)
                    mensagem = "Rendimento aplicado com sucesso."

                resultado = {"acao": acao, "valor": f"{valor:.2f}", "saldo": f"{conta.getSaldo:.2f}"}
            except ValueError as erro:
                mensagem = str(erro)

    # Poupanças da agência ativa, para o usuário saber quais contas existem
    contas_poupanca = []
    for cliente in agencia.listar_clientes():
        for conta in agencia.listar_contas_cliente(cliente.cpf):
            if isinstance(conta, ContaPoupanca):
                contas_poupanca.append({
                    "numero": conta.numero,
                    "titular": cliente.nome,
                    "cpf": cliente.cpf,
                    "saldo": f"{conta.getSaldo:.2f}",
                    "taxa": f"{conta.taxa_rendimento * 100:.2f}"
                })
    contas_poupanca.sort(key = lambda c: (c["titular"].lower(), c["numero"]))

    return render_template("poupanca.html", agencia = agencia, mensagem = mensagem, resultado = resultado, contas_poupanca = contas_poupanca)

@app.route("/relatorios")

def pagina_relatorios():
    
    return render_template("relatorios.html")

@app.route("/relatorios/banco")

def relatorio_banco_w():
    resumo = ResumoBancario(agencia)

    return render_template("relatorio_banco.html", resumo=resumo)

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
