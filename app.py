import atexit

from flask import Flask, render_template, request, redirect, url_for
from dados import carregar_dados, salvar_dados
from relatorio import ResumoBancario
from clientes import Cliente, normalizar_cpf
from agencias import Agencia, encontrar_agencia
from contas import ContaCorrente, ContaPoupanca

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
            conta.append(conta)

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

    cliente = agencia.buscar_cliente(cpf)

    if cliente is None:
        mensagem = "Cliente não encontrado."
    elif len(cliente.get_contas()) > 0:
        mensagem = "O cliente ainda possui uma conta."
    else:
        agencia.clientes.remove(cliente)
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
    clientes, agencias, contas = carregar_dados()

    lista_contas = listar_contas(contas)

    if lista_contas == False:
        lista_contas = []
    mensagem = request.args.get("mensagem", "")

    return render_template("contas.html", contas = lista_contas, mensagem = mensagem)

#Página para cadastrar conta
@app.route("/contas/cadastrar", methods = ["GET", "POST"])

def cadastrar_conta_w():

    if request.method == "POST":

        maior_num_conta = len(agencia.contas)
        saldo = float(request.form["saldo"])
        tipo_conta = int(request.form["tipo_conta"])
        
        if tipo_conta == 1:
            agencia.contas.append(ContaCorrente(saldo, (maior_num_conta+1)))
        elif tipo_conta == 2:
            agencia.contas.append(ContaPoupanca(saldo, (maior_num_conta+1)))        

            return redirect(url_for("pagina_contas", mensagem = "Conta cadastrada com sucesso."))
    return render_template("cadastrar_conta.html", mensagem = "...")

#Página para procurar conta
@app.route("/contas/procurar", methods = ["GET", "POST"])

def procurar_conta_w():
    conta = None
    mensagem = ""

    if request.method == "POST":

        num_conta = int(request.form["num_conta"])
        try:
            conta = agencia.contas[num_conta]
        except KeyError:
            mensagem = "Erro: conta não encontrada."

    return render_template("procurar_conta.html", conta = conta, mensagem = mensagem)

#Página para listar contas de um cliente
@app.route("/contas/cliente", methods = ["GET", "POST"])

def contas_cliente_w():
    contas_cliente = None
    mensagem = ""

    if request.method == "POST":

        cpf = request.form["cpf"]
        try:
            contas_cliente = agencia.listar_contas_clientes(cpf)
            if not contas_cliente:
                mensagem = "O cliente não possui contas."
        except KeyError:
                mensagem = "Erro: o cliente não possui contas."

        
    return render_template("contas_cliente.html", contas = contas_cliente, mensagem = mensagem)

#Página para listar contas com saldo positivo
@app.route("/contas/positivas")

def contas_positivas_w():

    try:
        contas = agencia.contas
    except KeyError:
            mensagem = "Erro: o cliente não possui contas."
    contas_positivas = filter(lambda conta: conta.saldo > 0 , contas)

    return render_template("contas_positivas.html", contas = contas_positivas, mensagem = mensagem)

#Página para listar titulares de uma conta
@app.route("/contas/titulares", methods = ["GET", "POST"])

def titulares_conta_w():
    titulares = None
    mensagem = ""

    if request.method == "POST":
        clientes, agencias, contas = carregar_dados()

        num_conta = int(request.form["num_conta"])
        num_agencia = request.form["num_agencia"]

        resultado = listar_titulares(contas, num_conta, num_agencia)
        if resultado == False:
            mensagem = "Conta não encontrada."
        else:
            titulares = resultado
    return render_template("titulares_conta.html", titulares = titulares, mensagem = mensagem)

#Página para excluir conta
@app.route("/contas/excluir", methods = ["GET", "POST"])

def excluir_conta_w():
    mensagem = ""

    if request.method == "POST":

        num_conta = int(request.form["num_conta"])

        try:
            for conta in agencia.contas:
                if conta.num_conta == num_conta:
                    agencia.contas.remove(conta)
        except KeyError:
            mensagem = "Erro: conta não encontrada."


            return redirect(url_for("pagina_contas", mensagem = "Conta excluída com sucesso."))
    return render_template( "excluir_conta.html", mensagem = mensagem)

#Página principal das operações bancárias
@app.route("/operacoes")

def pagina_operacoes():
    return render_template("operacoes.html")

#Página para consultar saldo
@app.route("/operacoes/saldo", methods = ["GET", "POST"])

def consultar_saldo_w():
    saldo = None
    mensagem = ""

    if request.method == "POST":

        num_conta = int(request.form["num_conta"])

        try:
            num_conta.saldo
        except KeyError:
            mensagem = "Erro: conta não encontrada."

    return render_template("consultar_saldo.html", saldo = saldo, mensagem = mensagem)

#Página para realizar depósito
@app.route("/operacoes/deposito", methods = ["GET", "POST"])

def deposito_w():
    mensagem = ""

    if request.method == "POST":

        num_conta = int(request.form["num_conta"])
        valor = float(request.form["valor"])
        try:
            for conta in agencia.contas:
                if conta.num_conta == num_conta:
                    conta.depositar(valor)
        except KeyError:
            mensagem = "Erro: conta não encontrada."

        mensagem = "Depósito realizado com sucesso."
    return render_template("deposito.html", mensagem = mensagem)

#Página para realizar saque
@app.route("/operacoes/saque", methods = ["GET", "POST"])

def saque_w():
    mensagem = ""

    if request.method == "POST":

        num_conta = int(request.form["num_conta"])
        valor = float(request.form["valor"])
        try:
            for conta in agencia.contas:
                if conta.num_conta == num_conta:
                    conta.sacar(valor)
        except KeyError:
            mensagem = "Erro: conta não encontrada."

        mensagem = "Saque realizado com sucesso."
    return render_template("saque.html", mensagem = mensagem)

#Página para realizar transferência
@app.route("/operacoes/transferencia", methods = ["GET", "POST"])

def transferencia_w():
    mensagem = ""

    if request.method == "POST":

        conta_origem = int(request.form["conta_origem"])
        conta_destino = int(request.form["conta_destino"])
        valor = float(request.form["valor"])
        try:
            for conta in agencia.contas:
                if conta.num_conta == conta_origem:
                    origem_encontrada = conta
                if conta.num_conta == conta_destino:
                    destino_encontrado = conta
            origem_encontrada.transferencia(valor, destino_encontrado)
        except KeyError:
            mensagem = "Erro: conta(s) não encontrada(s)."
            
        mensagem = "Transferência realizada com sucesso."
    return render_template("transferencia.html", mensagem = mensagem)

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
        elif titular.cpf != normalizar_cpf(cpf):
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