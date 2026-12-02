from abc import ABC, abstractmethod
from datetime import date

class Conta(ABC):


    def __init__(self, numero, saldo, agencia=1):
        if saldo < 0:
            self.__saldo = 0
        else:    
            self.__saldo = saldo
        self.__numero = numero
        self.agencia = agencia
    def __str__(self):
        return f"""
    ---- DADOS DA CONTA ----
    Número da conta: {self.__numero}
    Tipo da conta: {self.tipo_conta}
    Saldo disponível: {self.getSaldo}
    """
    @property
    def getSaldo(self):
        return self.__saldo
    @getSaldo.setter
    def getSaldo(self, valor):
        self.__saldo = valor
    @property
    def numero(self):
        return self.__numero  
    def validacao_valor(self, valor):
        if valor <= 0:
            raise ValueError("Valor inválido.")
        return True
    def validacao_saida(self, valor): 
        if valor > self.getSaldo:
            raise ValueError("Saldo insuficiente.")
        return True
    def depositar(self, valor):
        self.validacao_valor(valor)
        self.__saldo += valor
    @abstractmethod
    def sacar(self, valor):
        pass
    def transferencia(self, valor, conta_destino):
        if self.__numero == conta_destino.numero:
            raise ValueError("As contas de origem e destino são a mesma.")
        self.validacao_valor(valor)
        self.validacao_saida(valor)
        self.sacar(valor)
        conta_destino.depositar(valor)
    @abstractmethod
    def tipo_conta(self):
        pass

class ContaCorrente(Conta):

    def __init__(self, numero, saldo, tarifaMensal):
        super().__init__(numero, saldo)
        self._limiteChequeEspecial = 200
        self._tarifaMensal = tarifaMensal
        self._chavesPix = [] 
    def __str__(self):
        base = super().__str__() 
        return f"{base}\nCheque especial disponível: {self._limiteChequeEspecial}"
    def validacao_saida(self, valor): 
        if valor > self.getSaldo:
            return False
        return True
    def sacar(self, valor):
        self.validacao_valor(valor)
        if self.validacao_saida(valor):
            self.getSaldo = self.getSaldo - valor
        elif self.getSaldo + self._limiteChequeEspecial >= valor:
            self._limiteChequeEspecial -= valor - self.getSaldo
            self.getSaldo = 0
        else:
            raise ValueError("Saldo insuficiente.")      
    def cobrarTarifaMensal(self):
        if self.validacao_saida(self._tarifaMensal):
            self.getSaldo = self.getSaldo - self._tarifaMensal
        else:
            if self._limiteChequeEspecial >= self._tarifaMensal - self.getSaldo:
                self._limiteChequeEspecial -= self._tarifaMensal - self.getSaldo 
                self.getSaldo = 0
            else:
                raise ValueError("Saldo insuficiente.")
    def cadastrarChavePix(self, chave):
        if chave in self._chavesPix:
            raise KeyError("Chave já existente")
        else:
            self._chavesPix.append(chave)        

    def tipo_conta(self):
        return "Corrente"

class ContaPoupanca(Conta):

    TAXA_RENDIMENTO_PADRAO = 0.005

    def __init__(self, numero, saldo, taxa_rendimento=TAXA_RENDIMENTO_PADRAO, agencia=1):
        super().__init__(numero, saldo, agencia)
        if taxa_rendimento < 0:
            raise ValueError("Taxa de rendimento inválida.")
        self.taxa_rendimento = taxa_rendimento
        self.transacoes = []

    def __str__(self):
        return f"""
    ---- DADOS DA CONTA ----
    Número da conta: {self.numero}
    Tipo da conta: {self.tipo_conta()}
    Saldo disponível: {self.getSaldo}
    Taxa de rendimento mensal: {self.taxa_rendimento * 100:.2f}%
    """

    # Nome do diagrama: taxaRendimento
    @property
    def taxaRendimento(self):
        return self.taxa_rendimento

    @taxaRendimento.setter
    def taxaRendimento(self, valor):
        if valor < 0:
            raise ValueError("Taxa de rendimento inválida.")
        self.taxa_rendimento = valor

    def _registrar(self, tipo, valor):
        self.transacoes.append({
            "tipo": tipo,
            "valor": round(valor, 2),
            "data": date.today().isoformat()
        })

    def _validar_meses(self, meses):
        if type(meses) != int or meses < 1:
            raise ValueError("Quantidade de meses inválida.")

    def depositar(self, valor):
        super().depositar(valor)
        self.getSaldo = round(self.getSaldo, 2)
        self._registrar("DEPOSITO", valor)

    def sacar(self, valor):
        """Saca `valor`. Retorna True se sacou e False se o valor é inválido ou maior
        que o saldo (a poupança nunca fica negativa e não tem cheque especial)."""
        try:
            self.validacao_valor(valor)
            self.validacao_saida(valor)
        except (ValueError, TypeError):
            return False

        self.getSaldo = round(self.getSaldo - valor, 2)
        self._registrar("SAQUE", valor)
        return True

    def aplicar_rendimento(self, meses=1):
        """Credita o rendimento (juros simples) de `meses` meses e devolve o valor rendido."""
        self._validar_meses(meses)

        rendimento = round(self.getSaldo * self.taxa_rendimento * meses, 2)

        # conta zerada simplesmente não rende
        if rendimento > 0:
            self.getSaldo = round(self.getSaldo + rendimento, 2)
            self._registrar("RENDIMENTO", rendimento)

        return rendimento

    def consultar_projecao_rendimento(self, meses):
        """Quanto a conta renderia em `meses` meses, SEM alterar o saldo."""
        self._validar_meses(meses)
        return round(self.getSaldo * self.taxa_rendimento * meses, 2)

    def resgate_total(self):
        """Retira todo o saldo da poupança e devolve o valor resgatado."""
        valor = round(self.getSaldo, 2)

        if valor <= 0:
            return 0.0

        self.getSaldo = 0
        self._registrar("SAQUE", valor)
        return valor

    def tipo_conta(self):
        return "Poupança"

    # Nomes do diagrama
    aplicarRendimento = aplicar_rendimento
    consultarProjecaoRendimento = consultar_projecao_rendimento
    resgateTotal = resgate_total