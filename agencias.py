from clientes import Cliente, normalizar_cpf

def _contas_do_cliente(cliente):
    return cliente.get_contas()


class Agencia:

    def __init__(self, numero, nome="", endereco=""):
        self.numero = str(numero).strip()
        self.nome = nome.strip()
        self.endereco = endereco.strip()
        self.clientes = []

    def __str__(self):
        return f"Agência {self.numero} - {self.nome}"

    # Clientes
    def adicionar_cliente(self, cliente, cadastro=None):
    
        if isinstance(cliente, str):
            cpf = normalizar_cpf(cliente)
            cliente = None

            for candidato in (cadastro or []):
                if cliente is None and candidato.cpf == cpf:
                    cliente = candidato

            if cliente is None:
                raise ValueError("Cliente não encontrado para o CPF informado.")

        if not isinstance(cliente, Cliente) or cliente._agencia is not None:
            return False
        if self.buscar_cliente(cliente.cpf) is not None:
            return False

        for conta in cliente.get_contas():
            if conta.agencia is not None and conta.agencia is not self:
                return False
            if self.buscar_conta(conta.numero) is not None:
                return False

        self.clientes.append(cliente)
        cliente._agencia = self
        for conta in cliente.get_contas():
            conta.agencia = self
        return True

    def remover_cliente(self, cpf):
        # -1: não encontrado | 0: ainda tem conta | 1: removido
        cliente = self.buscar_cliente(cpf)

        if cliente is None:
            return -1

        if _contas_do_cliente(cliente) or getattr(cliente, "_contas_preservadas", []):
            return 0

        self.clientes.remove(cliente)
        cliente._agencia = None
        return 1

    def buscar_cliente(self, cpf):
        cpf = normalizar_cpf(cpf)

        for cliente in self.clientes:
            if cliente.cpf == cpf:
                return cliente

        return None

    def listar_clientes(self):
        return self.clientes

    #  Contas (sempre através dos clientes) 
    @property
    def contas(self):
        todas = []

        for cliente in self.clientes:
            todas.extend(_contas_do_cliente(cliente))

        return tuple(todas)

    def adicionar_conta(self, cliente, conta):
        """Vincula uma conta a um único titular desta agência."""
        if cliente not in self.clientes:
            return False
        return cliente.adicionar_conta(conta)

    def listar_contas(self):
        return list(self.contas)

    def buscar_conta(self, numero_conta):
        numero_conta = str(numero_conta).strip()

        for conta in self.contas:
            if str(conta.numero) == numero_conta:
                return conta

        return None

    def buscar_cliente_da_conta(self, numero_conta):
        numero_conta = str(numero_conta).strip()

        for cliente in self.clientes:
            for conta in _contas_do_cliente(cliente):
                if str(conta.numero) == numero_conta:
                    return cliente

        return None

    def listar_contas_cliente(self, cpf):
        cliente = self.buscar_cliente(cpf)

        if cliente is None:
            return []

        return list(_contas_do_cliente(cliente))

    def listar_contas_positivas(self):
        contas_positivas = []

        for conta in self.contas:
            if conta.getSaldo > 0:
                contas_positivas.append(conta)

        return contas_positivas

    def quantidade_contas(self):
        return len(self.contas)

    def montante(self):
        total = 0.0

        for conta in self.contas:
            total += conta.getSaldo

        return total

    def proximo_numero_conta(self, agencias=None):
        return proximo_numero_conta(agencias if agencias is not None else [self])

    #  Nomes do diagrama) 
    adicionarCliente = adicionar_cliente
    getClientes = listar_clientes
    get_clientes = listar_clientes
    listar_contas_clientes = listar_contas_cliente 


#  Funções de apoio 
def encontrar_agencia(agencias, numero):
    # Procura uma Agencia dentro de uma lista de agências
    numero = str(numero).strip()

    for agencia in agencias:
        if agencia.numero == numero:
            return agencia

    return None


def proximo_numero_conta(agencias):

    maior_base = 10000

    for agencia in agencias:
        numeros = [conta.numero for conta in agencia.contas]
        # Não reutilizar números de registros preservados no JSON.
        registros = list(getattr(agencia, "_registros_preservados", []))
        for cliente in agencia.listar_clientes():
            numeros.extend(c.get("numero", "") for c in getattr(cliente, "_contas_preservadas", []) if isinstance(c, dict))
        for registro in registros:
            if isinstance(registro, dict) and isinstance(registro.get("contas"), list):
                numeros.extend(c.get("numero", "") for c in registro["contas"] if isinstance(c, dict))
        for numero in numeros:
            try:
                base = int(str(numero).split("-")[0])
            except ValueError:
                continue

            if base > maior_base:
                maior_base = base

    base = maior_base + 1
    return f"{base}-{base % 9}"