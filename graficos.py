import json
from plotly import graph_objects as go

def grafico_patrimonio(distribuicao):
    parcelas = [(conta, saldo) for conta, saldo in distribuicao if saldo > 0]
    if not parcelas or any(saldo < 0 for conta, saldo in distribuicao):
        return None

    contas, saldos = zip(*parcelas)
    figura = go.Figure(go.Pie(
        labels=contas, values=saldos, sort=False, textinfo="label+percent",
        hovertemplate="%{label}<br>R$ %{value:,.2f}<extra></extra>",
    ))
    figura.update_layout(separators=",.", margin=dict(t=30, b=30))
    return json.loads(figura.to_json())


def grafico_movimentacao(analise):
    if not analise.meses:
        return None

    meses, entradas, saidas = zip(*analise.meses)
    rotulos = [mes.strftime("%m/%Y") for mes in meses]
    figura = go.Figure([
        go.Bar(name="Entradas", x=rotulos, y=entradas, marker_color="#13765f"),
        go.Bar(name="Saídas", x=rotulos, y=saidas, marker_color="#b55334"),
    ])
    figura.update_traces(hovertemplate="%{x}<br>R$ %{y:,.2f}")
    figura.update_layout(
        barmode="group", separators=",.", xaxis_title="Mês/ano", yaxis_title="Valor (R$)",
        yaxis_tickformat=",.2f", yaxis_tickprefix="R$ ", yaxis_automargin=True,
        margin=dict(t=20), legend=dict(orientation="h", y=1.12),
    )
    return json.loads(figura.to_json())


def grafico_evolucao(analise):
    if not analise.saldos_diarios:
        return None

    dias, saldos = zip(*analise.saldos_diarios)
    figura = go.Figure(go.Scatter(
        name="Saldo ao fim do dia", x=dias, y=saldos, mode="lines+markers",
        line=dict(color="#17496f", shape="hv"),
    ))
    if analise.tendencia:
        figura.add_scatter(
            name="Tendência linear", x=dias, y=analise.tendencia["saldos_ajustados"],
            mode="lines", line=dict(color="#b55334", dash="dash"),
        )
    figura.update_traces(hovertemplate="%{x|%d/%m/%Y}<br>R$ %{y:,.2f}")
    figura.update_layout(
        separators=",.", xaxis_title="Data do lançamento", yaxis_title="Saldo (R$)",
        yaxis_tickformat=",.2f", yaxis_tickprefix="R$ ", yaxis_automargin=True,
        xaxis_tickformat="%d/%m/%Y", margin=dict(t=20), legend=dict(orientation="h", y=1.12),
    )
    return json.loads(figura.to_json())