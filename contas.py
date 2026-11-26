from abc import ABC, abstractmethod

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

    # Regra herdada da Etapa 4: poupança rende 0,5% ao mês (1000 em 2 meses = 1010)
    TAXA_RENDIMENTO_PADRAO = 0.005

    def __init__(self, numero, saldo, taxa_rendimento=TAXA_RENDIMENTO_PADRAO):
        super().__init__(numero, saldo)
        if taxa_rendimento < 0:
            raise ValueError("Taxa de rendimento inválida.")
        self.taxa_rendimento = taxa_rendimento

    def __str__(self):
        return f"""
    ---- DADOS DA CONTA ----
    Número da conta: {self.numero}
    Tipo da conta: {self.tipo_conta()}
    Saldo disponível: {self.saldo}
    Taxa de rendimento mensal: {self.taxa_rendimento * 100:.2f}%
    """

    def aplicar_rendimento(self, meses=1):
        """Credita o rendimento (juros simples) de `meses` meses e devolve o valor rendido."""
        if type(meses) != int or meses < 1:
            raise ValueError("Quantidade de meses inválida.")
        rendimento = round(self.saldo * self.taxa_rendimento * meses, 2)
        # depositar() recusa valor 0; conta zerada simplesmente não rende
        if rendimento > 0:
            self.depositar(rendimento)
        return rendimento

    # sacar() é herdado de Conta: já recusa valor inválido e saldo insuficiente,
    # ou seja, a poupança nunca fica negativa.

    def tipo_conta(self):
        return "Poupança"

