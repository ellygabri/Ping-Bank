from datetime import date
from decimal import Decimal
from agencias import Agencia
from contas import ContaCorrente, ContaPoupanca


class ResumoBancario:
    # Reúne os indicadores de uma agência ou do conjunto de agências informado.
    def __init__(self, agencia):
        if isinstance(agencia, Agencia):
            agencias = [agencia]
        else:
            agencias = list(agencia)

        clientes = [cliente for unidade in agencias for cliente in unidade.listar_clientes()]
        contas = [conta for cliente in clientes for conta in cliente.get_contas()]
        saldos = list(map(lambda conta: conta.getSaldo, contas))

        self.quantidade_agencias = len(agencias)
        self.quantidade_clientes = len(clientes)
        self.quantidade_contas = len(contas)
        self.montante_total = round(sum(saldos), 2)
        self.menor_saldo = min(saldos, default=0.0)
        self.maior_saldo = max(saldos, default=0.0)
        self.saldo_medio = 0.0

        if self.quantidade_contas > 0:
            self.saldo_medio = self.montante_total / self.quantidade_contas

        self.quantidade_corrente = 0
        self.quantidade_poupanca = 0
        self.montante_corrente = 0.0
        self.montante_poupanca = 0.0

        for conta, saldo in zip(contas, saldos):
            if isinstance(conta, ContaCorrente):
                self.quantidade_corrente += 1
                self.montante_corrente += saldo
            elif isinstance(conta, ContaPoupanca):
                self.quantidade_poupanca += 1
                self.montante_poupanca += saldo

        self.montante_corrente = round(self.montante_corrente, 2)
        self.montante_poupanca = round(self.montante_poupanca, 2)


TIPOS_ENTRADA = {"DEPOSITO", "PIX_RECEBIDO", "RENDIMENTO"}
TIPOS_SAIDA = {"SAQUE", "PAGAMENTO", "PIX_ENVIADO", "TARIFA"}


def distribuicao_saldos(cliente):
    return [
        (f"{conta.tipo_conta()} {conta.numero}", conta.getSaldo)
        for conta in cliente.get_contas()
    ]


class AnaliseConta:
    def __init__(self, conta):
        movimentacao_diaria = {}
        movimentacao_mensal = {}
        self.lancamentos_omitidos = 0

        # O tipo define o sentido. Os lançamentos originais permanecem intactos.
        for transacao in conta.transacoes:
            tipo = transacao.getTipo
            try:
                dia = date.fromisoformat(transacao.getData)
            except (TypeError, ValueError):
                self.lancamentos_omitidos += 1
                continue

            if tipo in TIPOS_ENTRADA:
                coluna = 0
            elif tipo in TIPOS_SAIDA:
                coluna = 1
            else:
                self.lancamentos_omitidos += 1
                continue

            valor = abs(Decimal(str(transacao.getValor)))
            mes = dia.replace(day=1)
            totais = movimentacao_mensal.setdefault(mes, [Decimal(0), Decimal(0)])
            totais[coluna] += valor
            valor_liquido = valor if coluna == 0 else -valor
            movimentacao_diaria[dia] = movimentacao_diaria.get(dia, Decimal(0)) + valor_liquido

        self.meses = [
            (mes, float(entradas), float(saidas))
            for mes, (entradas, saidas) in sorted(movimentacao_mensal.items())
        ]
        dias = sorted(movimentacao_diaria)
        self.periodo = (dias[0], dias[-1]) if dias else None
        self.saldo_inicial = None
        self.saldos_diarios = []
        self.motivo_sem_serie = ""

        if self.lancamentos_omitidos:
            self.motivo_sem_serie = "O histórico contém lançamentos sem data válida ou de tipo desconhecido."
        elif not dias:
            self.motivo_sem_serie = "A conta não tem transações registradas."
        else:
            self._reconstruir_saldos(conta.getSaldo, dias, movimentacao_diaria)

        self.tendencia = calcular_tendencia(self.saldos_diarios)

    def _reconstruir_saldos(self, saldo_final, dias, movimentacao_diaria):
        # Deduz o saldo anterior aos lançamentos e soma o resultado líquido de cada dia.
        saldo_inicial = Decimal(str(saldo_final)) - sum(movimentacao_diaria.values())
        saldo = saldo_inicial
        saldos_diarios = []
        for dia in dias:
            saldo += movimentacao_diaria[dia]
            saldos_diarios.append((dia, saldo))

        if saldo_inicial < 0 or any(saldo < 0 for dia, saldo in saldos_diarios):
            self.motivo_sem_serie = "Os lançamentos e o saldo atual resultam em um saldo negativo na reconstrução."
            return

        self.saldo_inicial = float(saldo_inicial)
        self.saldos_diarios = [(dia, float(saldo)) for dia, saldo in saldos_diarios]


def calcular_tendencia(saldos_diarios):
    if len(saldos_diarios) < 2:
        return None

    primeira_data = saldos_diarios[0][0]
    dias = [(dia - primeira_data).days for dia, saldo in saldos_diarios]
    saldos = [saldo for dia, saldo in saldos_diarios]
    media_dias = sum(dias) / len(dias)
    media_saldos = sum(saldos) / len(saldos)

    # Mínimos quadrados com o tempo em dias e os saldos em reais.
    variacao_dias = sum((dia - media_dias) ** 2 for dia in dias)
    if variacao_dias == 0:
        return None

    covariacao = sum(
        (dia - media_dias) * (saldo - media_saldos)
        for dia, saldo in zip(dias, saldos)
    )
    inclinacao = covariacao / variacao_dias
    intercepto = media_saldos - inclinacao * media_dias
    if round(inclinacao, 2) == 0:
        direcao = "aproximadamente estável"
    elif inclinacao > 0:
        direcao = "crescente"
    else:
        direcao = "decrescente"

    return {
        "inclinacao": inclinacao,
        "direcao": direcao,
        "saldos_ajustados": [intercepto + inclinacao * dia for dia in dias],
    }