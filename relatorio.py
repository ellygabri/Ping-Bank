from contas import ContaCorrente, ContaPoupanca


class ResumoBancario:
    def __init__(self, agencia):
        clientes = agencia.listar_clientes()
        contas = []

        for cliente in clientes:
            for conta in cliente.get_contas():
                contas.append(conta)

        self.quantidade_clientes = len(clientes)
        self.quantidade_contas = len(contas)

        self.montante_total = 0.0

        self.quantidade_corrente = 0
        self.quantidade_poupanca = 0

        self.montante_corrente = 0.0
        self.montante_poupanca = 0.0

        self.menor_saldo = 0.0
        self.maior_saldo = 0.0
        self.saldo_medio = 0.0

        for conta in contas:

            saldo = conta.getSaldo
            self.montante_total += saldo

            if isinstance(conta, ContaCorrente):
                self.quantidade_corrente += 1
                self.montante_corrente += saldo

            elif isinstance(conta, ContaPoupanca):
                self.quantidade_poupanca += 1
                self.montante_poupanca += saldo

        if len(contas) > 0:
            self.menor_saldo = contas[0].getSaldo
            self.maior_saldo = contas[0].getSaldo

            for conta in contas:
                if conta.getSaldo < self.menor_saldo:
                    self.menor_saldo = conta.getSaldo

                if conta.getSaldo > self.maior_saldo:
                    self.maior_saldo = conta.getSaldo

            self.saldo_medio = self.montante_total / len(contas)