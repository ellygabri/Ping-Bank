from abc import ABC, abstractmethod
from datetime import date
from math import isfinite


def _numero_finito(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False

    try:
        return isfinite(valor)
    except OverflowError:
        return False


class Conta(ABC):

    def __init__(self, numero, saldo, agencia=None):
        if not _numero_finito(saldo) or saldo < 0:
            raise ValueError("Saldo inicial inválido.")
        self.__saldo = round(saldo, 2)
        self.__numero = str(numero).strip()
        self.agencia = agencia
        self._titular = None
        self.transacoes = []

    def __str__(self):
        return f"""
    ---- DADOS DA CONTA ----
    Número da conta: {self.__numero}
    Tipo da conta: {self.tipo_conta()}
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
        if not _numero_finito(valor) or valor <= 0 or round(valor, 2) != valor:
            raise ValueError("Valor inválido. Informe um valor positivo com até duas casas decimais.")
        return True

    def validacao_saida(self, valor):
        if valor > self.getSaldo:
            raise ValueError("Saldo insuficiente.")
        return True

    def depositar(self, valor, tipo_transacao="DEPOSITO"):
        self._validar_tipo_transacao(tipo_transacao)
        self.__saldo = self._saldo_apos_deposito(valor)

    def _validar_tipo_transacao(self, tipo_transacao):
        if not isinstance(tipo_transacao, str) or not tipo_transacao.strip():
            raise ValueError("Tipo de transação inválido.")

    def _saldo_apos_deposito(self, valor):
        self.validacao_valor(valor)
        saldo = self.__saldo + valor
        if not _numero_finito(saldo):
            raise ValueError("Saldo fora do limite numérico.")
        return round(saldo, 2)

    @abstractmethod
    def sacar(self, valor, tipo_transacao="SAQUE"):
        pass

    def transferencia(self, valor, conta_destino):
        return self._transferir(valor, conta_destino, "SAQUE", "DEPOSITO")

    def transferencia_pix(self, valor, conta_destino):
        return self._transferir(valor, conta_destino, "PIX_ENVIADO", "PIX_RECEBIDO")

    def pode_sacar(self, valor):
        self.validacao_valor(valor)
        return valor <= self.getSaldo

    def validar_transferencia(self, valor, conta_destino):
        if not isinstance(conta_destino, Conta):
            raise ValueError("Conta de destino inválida.")
        if self.numero == conta_destino.numero:
            raise ValueError("As contas de origem e destino são a mesma.")
        # Confere se o destino pode receber antes de debitar a origem.
        conta_destino._saldo_apos_deposito(valor)
        return self.pode_sacar(valor)

    def _transferir(self, valor, conta_destino, tipo_saida, tipo_entrada):
        if not self.validar_transferencia(valor, conta_destino):
            return False
        if not self.sacar(valor, tipo_saida):
            return False
        conta_destino.depositar(valor, tipo_entrada)
        return True

    @abstractmethod
    def tipo_conta(self):
        pass

    @abstractmethod
    def _registrar(self, tipo, valor):
        pass


class ContaCorrente(Conta):

    def __init__(self, numero, saldo, tarifaMensal=0.0, agencia=None):
        super().__init__(numero, saldo, agencia)
        if not _numero_finito(tarifaMensal) or tarifaMensal < 0 or round(tarifaMensal, 2) != tarifaMensal:
            raise ValueError("Tarifa mensal inválida.")
        self._limiteChequeEspecial = 200.0
        self._tarifaMensal = tarifaMensal
        self._chavesPix = []

    def __str__(self):
        base = super().__str__()
        return f"{base}\nCheque especial disponível: {self._limiteChequeEspecial}"

    def _registrar(self, tipo, valor):
        self.transacoes.append(Transacao(tipo, valor, data = date.today().isoformat()))
        
    def depositar(self, valor, tipo_transacao="DEPOSITO"):
        super().depositar(valor, tipo_transacao)
        self._registrar(tipo_transacao, valor)

    def validacao_saida(self, valor):
        return valor <= self.getSaldo

    def pode_sacar(self, valor):
        self.validacao_valor(valor)
        return valor <= round(self.getSaldo + self._limiteChequeEspecial, 2)

    def _debitar(self, valor):
        if self.validacao_saida(valor):
            self.getSaldo = round(self.getSaldo - valor, 2)
        elif self.pode_sacar(valor):
            self._limiteChequeEspecial = round(self._limiteChequeEspecial - (valor - self.getSaldo), 2)
            self.getSaldo = 0.0
        else:
            return False
        return True

    def sacar(self, valor, tipo_transacao="SAQUE"):
        try:
            self.validacao_valor(valor)
            self._validar_tipo_transacao(tipo_transacao)
        except (ValueError, TypeError):
            return False

        if not self._debitar(valor):
            return False

        self._registrar(tipo_transacao, valor)
        return True

    def cobrarTarifaMensal(self):
        if self._tarifaMensal == 0:
            return
        if not self._debitar(self._tarifaMensal):
            raise ValueError("Saldo insuficiente.")
        self._registrar("TARIFA", self._tarifaMensal)

    def emitirExtrato(self):
        return list(self.transacoes)

    def cadastrarChavePix(self, chave):
        if not isinstance(chave, str) or not chave.strip():
            return False
        chave = chave.strip()
        if chave in self._chavesPix:
            return False
        self._chavesPix.append(chave)
        return True

    def possuiChavePix(self, chave):
        return isinstance(chave, str) and chave.strip() in self._chavesPix

    def tipo_conta(self):
        return "Corrente"


class ContaPoupanca(Conta):

    TAXA_RENDIMENTO_PADRAO = 0.005

    def __init__(self, numero, saldo, taxa_rendimento=TAXA_RENDIMENTO_PADRAO, agencia=None):
        super().__init__(numero, saldo, agencia)
        self.taxa_rendimento = taxa_rendimento

    @property
    def taxa_rendimento(self):
        return self._taxa_rendimento

    @taxa_rendimento.setter
    def taxa_rendimento(self, valor):
        if not _numero_finito(valor) or valor < 0:
            raise ValueError("Taxa de rendimento inválida.")
        self._taxa_rendimento = valor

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
        self.taxa_rendimento = valor

    def _registrar(self, tipo, valor):
        self.transacoes.append(Transacao(tipo, valor, data = date.today().isoformat()))


    def _validar_meses(self, meses):
        if type(meses) != int or meses < 1:
            raise ValueError("Quantidade de meses inválida.")

    def depositar(self, valor, tipo_transacao="DEPOSITO"):
        super().depositar(valor, tipo_transacao)
        self.getSaldo = round(self.getSaldo, 2)
        self._registrar(tipo_transacao, valor)

    def sacar(self, valor, tipo_transacao="SAQUE"):
        """Saca `valor`. Retorna True se sacou e False se o valor é inválido ou maior
        que o saldo (a poupança nunca fica negativa e não tem cheque especial)."""
        try:
            self.validacao_valor(valor)
            self._validar_tipo_transacao(tipo_transacao)
            self.validacao_saida(valor)
        except (ValueError, TypeError):
            return False

        self.getSaldo = round(self.getSaldo - valor, 2)
        self._registrar(tipo_transacao, valor)
        return True

    def aplicar_rendimento(self, meses=1):
        """Credita o rendimento (juros simples) de `meses` meses e devolve o valor rendido."""
        self._validar_meses(meses)

        rendimento = self.consultar_projecao_rendimento(meses)

        # conta zerada simplesmente não rende
        if rendimento > 0:
            self.getSaldo = round(self.getSaldo + rendimento, 2)
            self._registrar("RENDIMENTO", rendimento)

        return rendimento

    def consultar_projecao_rendimento(self, meses):
        """Quanto a conta renderia em `meses` meses, SEM alterar o saldo."""
        self._validar_meses(meses)
        try:
            rendimento = self.getSaldo * self.taxa_rendimento * meses
            if not isfinite(rendimento) or not isfinite(self.getSaldo + rendimento):
                raise ValueError("Rendimento fora do limite numérico.")
        except OverflowError as erro:
            raise ValueError("Rendimento fora do limite numérico.") from erro
        return round(rendimento, 2)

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

class Transacao:

    def __init__(self, tipo, valor, data=None):
        self._tipo = tipo.upper().strip()
        # O tipo indica o sentido da operação. O valor mantém o sinal recebido.
        self._valor = valor
        self._data = data if data is not None else date.today().isoformat()
    def __str__(self):
        return f"[{self._data}] {self._tipo}: R$ {self._valor:.2f}"
    @property
    def getTipo(self):
        return self._tipo
    @property
    def getValor(self):
        return self._valor
    @property
    def getData(self):
        return self._data

class HistoricoContaCliente:

    def __init__(self, saldo_inicial, saldo_final, num_conta, tipo_conta, transacoes=None):
        self._saldo_inicial = saldo_inicial
        self._saldo_final = saldo_final
        self._num_conta = num_conta
        self._tipo_conta = tipo_conta
        self.transacoes = transacoes
    @property
    def getSaldoInicial(self):
        return self._saldo_inicial
    @property
    def getSaldoFinal(self):
        return self._saldo_final
    @getSaldoFinal.setter
    def getSaldoFinal(self, saldo_recente):
        self._saldo_final = saldo_recente #Na apresentação do histórico, atualizar o valor desse atributo
    @property                             #com o "getSaldo" da conta, a fim de garantir fidelidade.
    def getNumConta(self):
        return self._num_conta
    @property
    def getTipoConta(self):
        return self._tipo_conta