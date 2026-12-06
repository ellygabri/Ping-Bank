import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import app as sistema
from agencias import Agencia, encontrar_agencia, proximo_numero_conta
from clientes import Cliente
from contas import Conta, ContaCorrente, ContaPoupanca
from dados import carregar_dados, salvar_dados

ANA = "529.982.247-25"
BETO = "111.444.777-35"
CARLA = "390.533.447-05"
ANA_N, BETO_N, CARLA_N = "52998224725", "11144477735", "39053344705"

DADOS_REAIS = os.path.join(RAIZ, "dados_bancarios.json")


def novo_cliente(nome, cpf):
    cliente = Cliente(nome, cpf, "(79) 99100-0001", nome.split()[0].lower() + "@email.com")
    # Garante a lista de contas mesmo se a Cliente não a criar no __init__
    if not hasattr(cliente, "contas"):
        cliente.contas = []
    return cliente


def montar_banco():
    centro = Agencia("0001", "Agência Centro", "Rua A, 1")
    sul = Agencia("0002", "Agência Sul", "Rua B, 2")

    ana, beto, carla = novo_cliente("Ana Araújo", ANA), novo_cliente("Beto Souza", BETO), novo_cliente("Carla Dias", CARLA)

    p1 = ContaPoupanca("10001-2", 1000.0, 0.005)
    c1 = ContaCorrente("10002-3", 300.0, 29.9)
    c1.cadastrarChavePix("ana@email.com")
    p2 = ContaPoupanca("10003-4", 500.0, 0.006)
    p3 = ContaPoupanca("10004-5", 200.0, 0.0055)
    p1.transacoes = [{"tipo": "DEPOSITO", "valor": 10.5, "data": "2026-09-04"}]

    for agencia, cliente, contas in ((centro, ana, [p1, c1]), (centro, beto, [p2]), (sul, carla, [p3])):
        agencia.adicionar_cliente(cliente)
        for conta in contas:
            conta.agencia = agencia
            cliente.adicionar_conta(conta)

    return [centro, sul]


class TestesAgencia(unittest.TestCase):
    def setUp(self):
        self.agencias = montar_banco()
        self.centro, self.sul = self.agencias

    def test_criacao(self):
        agencia = Agencia(1, "  Centro ", " Rua X ")
        self.assertEqual(agencia.numero, "1")
        self.assertEqual(agencia.nome, "Centro")
        self.assertEqual(agencia.endereco, "Rua X")
        self.assertEqual(agencia.listar_clientes(), [])
        self.assertEqual(agencia.contas, ())

    def test_adicionar_cliente_objeto(self):
        agencia = Agencia("9")
        ana = novo_cliente("Ana", ANA)
        self.assertTrue(agencia.adicionar_cliente(ana))
        self.assertIs(agencia.buscar_cliente(ANA_N), ana)

    def test_cliente_repetido_por_cpf_e_recusado(self):
        agencia = Agencia("9")
        agencia.adicionar_cliente(novo_cliente("Ana", ANA))
        self.assertFalse(agencia.adicionar_cliente(novo_cliente("Outra Ana", ANA_N)))
        self.assertEqual(len(agencia.listar_clientes()), 1)

    def test_adicionar_cliente_por_cpf_usa_o_cadastro(self):
        agencia = Agencia("9")
        cadastro = [novo_cliente("Ana", ANA), novo_cliente("Beto", BETO)]
        self.assertTrue(agencia.adicionar_cliente(BETO, cadastro))
        self.assertEqual(agencia.listar_clientes(), [cadastro[1]])
        self.assertFalse(agencia.adicionar_cliente("111.444.777-35", cadastro))  
    def test_adicionar_cliente_por_cpf_desconhecido(self):
        with self.assertRaises(ValueError):
            Agencia("9").adicionar_cliente(ANA, [])
        with self.assertRaises(ValueError):
            Agencia("9").adicionar_cliente(ANA)

    def test_nomes_do_diagrama(self):
        agencia = Agencia("9")
        ana = novo_cliente("Ana", ANA)
        agencia.adicionarCliente(ana)
        self.assertEqual(agencia.getClientes(), [ana])
        self.assertEqual(agencia.get_clientes(), [ana])

    def test_buscar_cliente(self):
        ana = self.centro.buscar_cliente(ANA_N)
        self.assertEqual(ana.nome, "Ana Araújo")
        self.assertIs(self.centro.buscar_cliente(ANA), ana)          
        self.assertIs(self.centro.buscar_cliente(" 529.982.247-25 "), ana)
        self.assertIsNone(self.centro.buscar_cliente(CARLA))        

    def test_remover_cliente(self):
        agencia = Agencia("9")
        agencia.adicionar_cliente(novo_cliente("Ana", ANA))
        self.assertEqual(agencia.remover_cliente("00000000000"), -1)
        self.assertEqual(agencia.remover_cliente(ANA), 1)
        self.assertEqual(agencia.listar_clientes(), [])

    def test_nao_remove_cliente_com_conta(self):
        self.assertEqual(self.centro.remover_cliente(ANA), 0)
        self.assertIsNotNone(self.centro.buscar_cliente(ANA))

    def test_contas_vem_dos_clientes(self):
        numeros = sorted(c.numero for c in self.centro.contas)
        self.assertEqual(numeros, ["10001-2", "10002-3", "10003-4"])
        self.assertEqual(len(self.sul.contas), 1)
        with self.assertRaises(AttributeError):
            self.centro.contas.append(ContaPoupanca("1", 0))

    def test_listar_contas_e_quantidade(self):
        self.assertEqual(len(self.centro.listar_contas()), 3)
        self.assertEqual(self.centro.quantidade_contas(), 3)
        self.assertEqual(self.sul.quantidade_contas(), 1)

    def test_buscar_conta(self):
        conta = self.centro.buscar_conta("10003-4")
        self.assertIsInstance(conta, ContaPoupanca)
        self.assertIs(self.centro.buscar_conta(" 10003-4 "), conta)
        self.assertIsNone(self.centro.buscar_conta("10004-5"))      
        self.assertIsNone(self.centro.buscar_conta("99999-9"))

    def test_buscar_cliente_da_conta(self):
        self.assertEqual(self.centro.buscar_cliente_da_conta("10002-3").cpf, ANA_N)
        self.assertEqual(self.centro.buscar_cliente_da_conta("10003-4").cpf, BETO_N)
        self.assertIsNone(self.centro.buscar_cliente_da_conta("10004-5"))

    def test_listar_contas_cliente(self):
        self.assertEqual([c.numero for c in self.centro.listar_contas_cliente(ANA)], ["10001-2", "10002-3"])
        self.assertEqual(self.centro.listar_contas_cliente(CARLA), [])
        self.assertEqual(self.centro.listar_contas_clientes(ANA), self.centro.listar_contas_cliente(ANA))

    def test_listar_contas_positivas(self):
        self.centro.buscar_conta("10003-4").resgate_total()
        self.assertEqual(sorted(c.numero for c in self.centro.listar_contas_positivas()), ["10001-2", "10002-3"])

    def test_montante(self):
        self.assertAlmostEqual(self.centro.montante(), 1800.0)
        self.assertAlmostEqual(self.sul.montante(), 200.0)
        self.assertEqual(Agencia("9").montante(), 0.0)

    def test_encontrar_agencia(self):
        self.assertIs(encontrar_agencia(self.agencias, "0002"), self.sul)
        self.assertIs(encontrar_agencia(self.agencias, " 0001 "), self.centro)
        self.assertIsNone(encontrar_agencia(self.agencias, "0003"))

    def test_proximo_numero_conta_olha_o_banco_inteiro(self):
        self.assertEqual(proximo_numero_conta(self.agencias), "10005-6")
        self.assertEqual(self.centro.proximo_numero_conta(self.agencias), "10005-6")
        self.assertEqual(self.centro.proximo_numero_conta(), "10004-5")  
        self.assertEqual(proximo_numero_conta([Agencia("9")]), "10001-2") 

    def test_str(self):
        self.assertEqual(str(self.centro), "Agência 0001 - Agência Centro")



class TestesContaPoupanca(unittest.TestCase):
    def test_e_uma_conta(self):
        conta = ContaPoupanca("1", 0)
        self.assertIsInstance(conta, Conta)
        self.assertEqual(conta.tipo_conta(), "Poupança")

    def test_taxa_padrao_e_nome_do_diagrama(self):
        conta = ContaPoupanca("1", 100)
        self.assertEqual(conta.taxa_rendimento, 0.005)
        self.assertEqual(conta.taxaRendimento, 0.005)
        conta.taxaRendimento = 0.01
        self.assertEqual(conta.taxa_rendimento, 0.01)

    def test_taxa_negativa_e_recusada(self):
        with self.assertRaises(ValueError):
            ContaPoupanca("1", 100, taxa_rendimento=-0.01)
        with self.assertRaises(ValueError):
            ContaPoupanca("1", 100).taxaRendimento = -1

    def test_saldo_inicial_negativo_vira_zero(self):
        self.assertEqual(ContaPoupanca("1", -50).getSaldo, 0)

    def test_rendimento_um_mes(self):
        conta = ContaPoupanca("1", 500.0, 0.02)
        self.assertEqual(conta.aplicar_rendimento(), 10.0)
        self.assertEqual(conta.getSaldo, 510.0)

    def test_rendimento_dois_meses_regra_da_etapa_4(self):
        conta = ContaPoupanca("1", 1000.0)
        self.assertEqual(conta.aplicar_rendimento(2), 10.0)
        self.assertEqual(conta.getSaldo, 1010.0)

    def test_rendimento_arredonda_centavos(self):
        conta = ContaPoupanca("1", 333.33)
        self.assertEqual(conta.aplicar_rendimento(), 1.67)
        self.assertEqual(conta.getSaldo, 335.0)

    def test_conta_zerada_nao_rende_nem_da_erro(self):
        conta = ContaPoupanca("1", 0.0)
        self.assertEqual(conta.aplicar_rendimento(3), 0)
        self.assertEqual(conta.getSaldo, 0)
        self.assertEqual(conta.transacoes, [])

    def test_meses_invalidos(self):
        conta = ContaPoupanca("1", 100.0)
        for meses in (0, -1, 1.5, "2", True, None):
            with self.assertRaises(ValueError):
                conta.aplicar_rendimento(meses)
            with self.assertRaises(ValueError):
                conta.consultar_projecao_rendimento(meses)
        self.assertEqual(conta.getSaldo, 100.0)

    def test_projecao_nao_altera_a_conta(self):
        conta = ContaPoupanca("1", 1000.0)
        self.assertEqual(conta.consultar_projecao_rendimento(12), 60.0)
        self.assertEqual(conta.consultar_projecao_rendimento(1), 5.0)
        self.assertEqual(conta.getSaldo, 1000.0)
        self.assertEqual(conta.transacoes, [])

    def test_projecao_bate_com_o_rendimento_aplicado(self):
        conta = ContaPoupanca("1", 777.77, 0.0055)
        projetado = conta.consultar_projecao_rendimento(5)
        self.assertEqual(conta.aplicar_rendimento(5), projetado)

    def test_saque_valido(self):
        conta = ContaPoupanca("1", 100.0)
        self.assertIs(conta.sacar(40.0), True)
        self.assertEqual(conta.getSaldo, 60.0)

    def test_saque_do_saldo_inteiro(self):
        conta = ContaPoupanca("1", 100.0)
        self.assertIs(conta.sacar(100.0), True)
        self.assertEqual(conta.getSaldo, 0)

    def test_saque_recusado_devolve_false_e_nao_mexe_no_saldo(self):
        conta = ContaPoupanca("1", 100.0)
        for valor in (100.01, 0, -5, "10", None):
            self.assertIs(conta.sacar(valor), False)
        self.assertEqual(conta.getSaldo, 100.0)
        self.assertEqual(conta.transacoes, [])

    def test_saque_nao_acumula_erro_de_ponto_flutuante(self):
        conta = ContaPoupanca("1", 0.3)
        conta.sacar(0.1)
        self.assertEqual(conta.getSaldo, 0.2)

    def test_resgate_total(self):
        conta = ContaPoupanca("1", 250.75)
        self.assertEqual(conta.resgate_total(), 250.75)
        self.assertEqual(conta.getSaldo, 0)

    def test_resgate_de_conta_zerada(self):
        conta = ContaPoupanca("1", 0)
        self.assertEqual(conta.resgate_total(), 0.0)
        self.assertEqual(conta.transacoes, [])

    def test_resgate_duas_vezes(self):
        conta = ContaPoupanca("1", 100.0)
        conta.resgate_total()
        self.assertEqual(conta.resgate_total(), 0.0)

    def test_transacoes_registradas(self):
        conta = ContaPoupanca("1", 1000.0)
        conta.depositar(100.0)
        conta.sacar(50.0)
        conta.aplicar_rendimento()
        conta.resgate_total()
        self.assertEqual([t["tipo"] for t in conta.transacoes], ["DEPOSITO", "SAQUE", "RENDIMENTO", "SAQUE"])
        self.assertEqual([t["valor"] for t in conta.transacoes][:3], [100.0, 50.0, 5.25])
        for t in conta.transacoes:
            self.assertEqual(list(t.keys()), ["tipo", "valor", "data"])
            self.assertRegex(t["data"], r"^\d{4}-\d{2}-\d{2}$")

    def test_deposito_invalido_continua_levantando_erro(self):
        conta = ContaPoupanca("1", 100.0)
        with self.assertRaises(ValueError):
            conta.depositar(-1)
        self.assertEqual(conta.getSaldo, 100.0)

    def test_transferencia_entre_poupancas(self):
        a, b = ContaPoupanca("1", 100.0), ContaPoupanca("2", 0.0)
        a.transferencia(30.0, b)
        self.assertEqual((a.getSaldo, b.getSaldo), (70.0, 30.0))

    def test_nomes_do_diagrama(self):
        conta = ContaPoupanca("1", 1000.0)
        self.assertEqual(conta.consultarProjecaoRendimento(2), 10.0)
        self.assertEqual(conta.aplicarRendimento(), 5.0)
        self.assertEqual(conta.resgateTotal(), 1005.0)

    def test_texto_da_conta(self):
        texto = str(ContaPoupanca("10021-4", 100.0, 0.006))
        self.assertIn("10021-4", texto)
        self.assertIn("Poupança", texto)
        self.assertIn("0.60%", texto)


class TestesPersistencia(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.arquivo = os.path.join(self.pasta, "dados_bancarios.json")

    def tearDown(self):
        shutil.rmtree(self.pasta)

    def bytes_do_arquivo(self):
        with open(self.arquivo, "rb") as f:
            return f.read()

    def json_do_arquivo(self):
        return json.loads(self.bytes_do_arquivo().decode("utf-8"))

    def test_ciclo_salvar_e_carregar_recria_a_hierarquia(self):
        salvar_dados(montar_banco(), self.arquivo)
        agencias = carregar_dados(arquivo=self.arquivo)

        self.assertEqual([a.numero for a in agencias], ["0001", "0002"])
        centro = agencias[0]
        self.assertEqual((centro.nome, centro.endereco), ("Agência Centro", "Rua A, 1"))
        self.assertEqual([c.nome for c in centro.listar_clientes()], ["Ana Araújo", "Beto Souza"])
        self.assertEqual(centro.buscar_cliente(ANA).cpf, ANA_N)

        poupanca = centro.buscar_conta("10001-2")
        self.assertIsInstance(poupanca, ContaPoupanca)
        self.assertEqual((poupanca.getSaldo, poupanca.taxa_rendimento), (1000.0, 0.005))
        self.assertEqual(poupanca.transacoes, [{"tipo": "DEPOSITO", "valor": 10.5, "data": "2026-09-04"}])
        self.assertIs(poupanca.agencia, centro)

        corrente = centro.buscar_conta("10002-3")
        self.assertIsInstance(corrente, ContaCorrente)
        self.assertNotIsInstance(corrente, ContaPoupanca)
        self.assertEqual(corrente.getSaldo, 300.0)
        self.assertEqual(corrente._tarifaMensal, 29.9)
        self.assertEqual(corrente._chavesPix, ["ana@email.com"])

        self.assertEqual(agencias[1].buscar_conta("10004-5").taxa_rendimento, 0.0055)

    def test_clientes_ficam_com_as_contas_certas(self):
        salvar_dados(montar_banco(), self.arquivo)
        centro = carregar_dados(arquivo=self.arquivo)[0]
        self.assertEqual([c.numero for c in centro.buscar_cliente(ANA).contas], ["10001-2", "10002-3"])
        self.assertEqual([c.numero for c in centro.buscar_cliente(BETO).contas], ["10003-4"])

    def test_carregar_preenche_a_lista_recebida(self):
        salvar_dados(montar_banco(), self.arquivo)
        lista = [Agencia("lixo")]
        resultado = carregar_dados(lista, self.arquivo)
        self.assertIs(resultado, lista)
        self.assertEqual([a.numero for a in lista], ["0001", "0002"])

    def test_arquivo_inexistente_nao_da_erro(self):
        self.assertEqual(carregar_dados(arquivo=self.arquivo), [])

    def test_json_corrompido_e_guardado_e_sistema_inicia_vazio(self):
        with open(self.arquivo, "w", encoding="utf-8") as f:
            f.write("[ isso não é json")
        self.assertEqual(carregar_dados(arquivo=self.arquivo), [])
        self.assertTrue(os.path.exists(self.arquivo + ".corrompido"))

    def test_formato_antigo_nao_e_perdido(self):
        with open(self.arquivo, "w", encoding="utf-8") as f:
            json.dump({"clientes": [], "agencias": [], "contas": []}, f)
        self.assertEqual(carregar_dados(arquivo=self.arquivo), [])
        self.assertTrue(os.path.exists(self.arquivo + ".corrompido"))

    # ---- salvar ----
    def test_formato_do_arquivo(self):
        salvar_dados(montar_banco(), self.arquivo)
        conteudo = self.bytes_do_arquivo()
        self.assertFalse(conteudo.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\n", conteudo.replace(b"\r\n", b""))     
        self.assertIn("Araújo".encode("utf-8"), conteudo)          

        dados = json.loads(conteudo.decode("utf-8"))
        self.assertIsInstance(dados, list)
        self.assertEqual(list(dados[0].keys()), ["numero", "nome", "endereco", "clientes"])
        ana = dados[0]["clientes"][0]
        self.assertEqual(list(ana.keys()), ["nome", "cpf", "telefone", "email", "contas"])
        self.assertEqual(ana["cpf"], ANA)                          
        poupanca, corrente = ana["contas"]
        self.assertEqual(list(poupanca.keys()), ["tipo", "numero", "saldo", "agencia", "taxaRendimento", "transacoes"])
        self.assertEqual(poupanca["tipo"], "ContaPoupanca")
        self.assertEqual(poupanca["agencia"], "0001")
        self.assertEqual(list(corrente.keys()), ["tipo", "numero", "saldo", "agencia", "limiteChequeEspecial",
                                                 "tarifaMensal", "chavesPix", "transacoes"])
        self.assertEqual(corrente["tipo"], "ContaCorrente")

    def test_salvar_nao_deixa_arquivo_temporario(self):
        salvar_dados(montar_banco(), self.arquivo)
        self.assertEqual(os.listdir(self.pasta), ["dados_bancarios.json"])

    def test_carregar_e_salvar_sem_mexer_gera_arquivo_identico(self):
        salvar_dados(montar_banco(), self.arquivo)
        primeiro = self.bytes_do_arquivo()
        salvar_dados(carregar_dados(arquivo=self.arquivo), self.arquivo)
        self.assertEqual(self.bytes_do_arquivo(), primeiro)

    def test_operacoes_sobrevivem_ao_ciclo(self):
        salvar_dados(montar_banco(), self.arquivo)
        agencias = carregar_dados(arquivo=self.arquivo)
        poupanca = agencias[0].buscar_conta("10001-2")
        poupanca.aplicar_rendimento(2)
        poupanca.depositar(100.0)
        agencias[0].buscar_conta("10003-4").resgate_total()
        salvar_dados(agencias, self.arquivo)

        novas = carregar_dados(arquivo=self.arquivo)
        self.assertEqual(novas[0].buscar_conta("10001-2").getSaldo, 1110.0)
        self.assertEqual([t["tipo"] for t in novas[0].buscar_conta("10001-2").transacoes],
                         ["DEPOSITO", "RENDIMENTO", "DEPOSITO"])
        self.assertEqual(novas[0].buscar_conta("10003-4").getSaldo, 0)

    def test_cliente_e_conta_novos_sao_gravados(self):
        agencias = montar_banco()
        dora = novo_cliente("Dora Lima", "168.995.350-09")
        agencias[1].adicionar_cliente(dora)
        dora.adicionar_conta(ContaPoupanca("10005-5", 42.5))
        salvar_dados(agencias, self.arquivo)

        sul = carregar_dados(arquivo=self.arquivo)[1]
        self.assertEqual(sul.buscar_cliente("16899535009").nome, "Dora Lima")
        self.assertEqual(sul.buscar_conta("10005-5").getSaldo, 42.5)
        self.assertEqual(self.json_do_arquivo()[1]["clientes"][1]["cpf"], "168.995.350-09")
        self.assertEqual(self.json_do_arquivo()[1]["clientes"][1]["contas"][0]["agencia"], "0002")

    def test_conta_de_tipo_desconhecido_nao_se_perde(self):
        salvar_dados(montar_banco(), self.arquivo)
        dados = self.json_do_arquivo()
        dados[0]["clientes"][0]["contas"].append(
            {"tipo": "ContaSalario", "numero": "99999-0", "saldo": 77.0, "agencia": "0001", "transacoes": []})
        with open(self.arquivo, "w", encoding="utf-8") as f:
            json.dump(dados, f)

        agencias = carregar_dados(arquivo=self.arquivo)
        self.assertEqual(agencias[0].quantidade_contas(), 3)       
        salvar_dados(agencias, self.arquivo)
        contas = self.json_do_arquivo()[0]["clientes"][0]["contas"]
        self.assertEqual(contas[-1]["tipo"], "ContaSalario")        

    def test_cliente_invalido_nao_se_perde(self):
        salvar_dados(montar_banco(), self.arquivo)
        dados = self.json_do_arquivo()
        dados[0]["clientes"].append({"nome": "Fulano", "cpf": "123.456.789-00", "telefone": "1",
                                     "email": "f@e.com", "contas": []})
        with open(self.arquivo, "w", encoding="utf-8") as f:
            json.dump(dados, f)

        agencias = carregar_dados(arquivo=self.arquivo)
        self.assertEqual(len(agencias[0].listar_clientes()), 2)
        salvar_dados(agencias, self.arquivo)
        self.assertEqual(self.json_do_arquivo()[0]["clientes"][-1]["cpf"], "123.456.789-00")

    def test_salvar_uma_agencia_preserva_as_outras(self):
        salvar_dados(montar_banco(), self.arquivo)
        agencias = carregar_dados(arquivo=self.arquivo)
        agencias[1].buscar_conta("10004-5").depositar(100.0)

        salvar_dados(agencias[1], self.arquivo)                     
        dados = self.json_do_arquivo()
        self.assertEqual([a["numero"] for a in dados], ["0001", "0002"])
        self.assertEqual(dados[1]["clientes"][0]["contas"][0]["saldo"], 300.0)
        self.assertEqual(len(dados[0]["clientes"]), 2)

    def test_salvar_uma_agencia_nova_e_acrescentada(self):
        salvar_dados(montar_banco(), self.arquivo)
        salvar_dados(Agencia("0003", "Norte"), self.arquivo)
        self.assertEqual([a["numero"] for a in self.json_do_arquivo()], ["0001", "0002", "0003"])

    def test_arquivo_so_muda_quando_salvar_e_chamado(self):
        salvar_dados(montar_banco(), self.arquivo)
        antes = self.bytes_do_arquivo()

        agencias = carregar_dados(arquivo=self.arquivo)
        agencias[0].buscar_conta("10001-2").aplicar_rendimento(2)
        agencias[0].buscar_cliente(BETO).adicionar_conta(ContaPoupanca("10006-6", 5.0))
        self.assertEqual(self.bytes_do_arquivo(), antes)           

        salvar_dados(agencias, self.arquivo)
        self.assertNotEqual(self.bytes_do_arquivo(), antes)        

    def test_encerramento_do_programa_grava_o_json(self):
        salvar_dados(montar_banco(), self.arquivo)
        script = (
            "import sys; sys.path.insert(0, sys.argv[1])\n"
            "import app\n"
            "app.iniciar_sistema(arquivo=sys.argv[2])\n"
            "app.agencia.buscar_conta('10001-2').aplicar_rendimento(2)\n"
        )
        subprocess.run([sys.executable, "-c", script, RAIZ, self.arquivo], check=True, cwd=self.pasta)
        self.assertEqual(carregar_dados(arquivo=self.arquivo)[0].buscar_conta("10001-2").getSaldo, 1010.0)

    @unittest.skipUnless(os.path.exists(DADOS_REAIS), "dados_bancarios.json não está na raiz do projeto")
    def test_arquivo_real_carrega_com_todos_os_dados(self):
        agencias = carregar_dados(arquivo=DADOS_REAIS)
        with open(DADOS_REAIS, encoding="utf-8") as f:
            dados = json.load(f)
        self.assertEqual(len(agencias), len(dados))
        self.assertEqual(sum(len(a.listar_clientes()) for a in agencias),
                         sum(len(a["clientes"]) for a in dados))
        self.assertEqual(sum(a.quantidade_contas() for a in agencias),
                         sum(len(c["contas"]) for a in dados for c in a["clientes"]))
        self.assertTrue(any(isinstance(c, ContaPoupanca) for a in agencias for c in a.contas))
        self.assertTrue(any(isinstance(c, ContaCorrente) for a in agencias for c in a.contas))

    @unittest.skipUnless(os.path.exists(DADOS_REAIS), "dados_bancarios.json não está na raiz do projeto")
    def test_arquivo_real_volta_identico_byte_a_byte(self):
        salvar_dados(carregar_dados(arquivo=DADOS_REAIS), self.arquivo)
        with open(DADOS_REAIS, "rb") as f:
            self.assertEqual(self.bytes_do_arquivo(), f.read())

    @unittest.skipUnless(os.path.exists(DADOS_REAIS), "dados_bancarios.json não está na raiz do projeto")
    def test_arquivo_real_poupanca_rende_e_persiste(self):
        agencias = carregar_dados(arquivo=DADOS_REAIS)
        conta = next(c for c in agencias[0].contas if isinstance(c, ContaPoupanca) and c.getSaldo > 0)
        numero, antes = conta.numero, conta.getSaldo
        rendimento = conta.aplicar_rendimento(3)
        self.assertGreater(rendimento, 0)

        salvar_dados(agencias, self.arquivo)
        recarregada = carregar_dados(arquivo=self.arquivo)[0].buscar_conta(numero)
        self.assertEqual(recarregada.getSaldo, round(antes + rendimento, 2))
        self.assertEqual(recarregada.transacoes[-1]["tipo"], "RENDIMENTO")


class TestesWeb(unittest.TestCase):
    def setUp(self):
        sistema.agencias[:] = montar_banco()
        sistema.agencia = sistema.agencias[0]
        self.web = sistema.app.test_client()

    def tearDown(self):
        sistema.agencias.clear()
        sistema.agencia = None

    def pagina(self, url):
        return self.web.get(url).get_data(as_text=True)

    def poupanca(self, **campos):
        dados = {"num_conta": "10001-2", "cpf": ANA, "meses_decorridos": "2", "acao": "rendimento"}
        dados.update(campos)
        resposta = self.web.post("/operacoes/poupanca", data=dados)
        self.assertEqual(resposta.status_code, 200)
        return resposta.get_data(as_text=True)

    def saldo(self, numero):
        return sistema.agencia.buscar_conta(numero).getSaldo

    def test_pagina_transferencia_alterna_entre_formularios(self):
        transferencia = self.pagina("/operacoes/transferencia")
        self.assertIn('name = "conta_destino"', transferencia)
        self.assertIn('name = "cpf"', transferencia)
        self.assertNotIn('name = "chave_pix"', transferencia)

        pix = self.pagina("/operacoes/transferencia?modo=pix")
        self.assertIn('name = "chave_pix"', pix)
        self.assertIn('name = "conta_origem"', pix)
        self.assertIn('name = "valor"', pix)
        self.assertNotIn('name = "conta_destino"', pix)
        self.assertIn('class="botao botao-selecionado"', pix)
        self.assertIn('disabled aria-pressed="true"', pix)

    def test_pix_transfere_por_chave_e_registra_os_tipos_corretos(self):
        resposta = self.web.post("/operacoes/transferencia", data={
            "modo": "pix",
            "conta_origem": "10001-2",
            "chave_pix": "ana@email.com",
            "valor": "25.50",
        })

        self.assertIn("Pix realizado com sucesso.", resposta.get_data(as_text=True))
        origem = self.saldo("10001-2")
        destino = self.saldo("10002-3")
        self.assertEqual(origem, 974.5)
        self.assertEqual(destino, 325.5)
        transacao_saida = sistema.agencia.buscar_conta("10001-2").transacoes[-1]
        transacao_entrada = sistema.agencia.buscar_conta("10002-3").transacoes[-1]
        self.assertEqual(transacao_saida.getTipo, "PIX_ENVIADO")
        self.assertEqual(transacao_saida.getValor, -25.5)
        self.assertEqual(transacao_entrada.getTipo, "PIX_RECEBIDO")
        self.assertEqual(transacao_entrada.getValor, 25.5)

    def test_pix_com_chave_inexistente_nao_altera_saldos(self):
        resposta = self.web.post("/operacoes/transferencia", data={
            "modo": "pix",
            "conta_origem": "10001-2",
            "chave_pix": "inexistente@email.com",
            "valor": "25.50",
        })

        self.assertIn("Chave Pix não encontrada.", resposta.get_data(as_text=True))
        self.assertEqual(self.saldo("10001-2"), 1000.0)
        self.assertEqual(self.saldo("10002-3"), 300.0)

    def test_transferencia_tradicional_continua_funcionando(self):
        resposta = self.web.post("/operacoes/transferencia", data={
            "modo": "transferencia",
            "conta_origem": "10001-2",
            "cpf": ANA,
            "conta_destino": "10002-3",
            "agencia_destino": "0001",
            "valor": "25.50",
        })

        self.assertIn("Transferência realizada com sucesso.", resposta.get_data(as_text=True))
        self.assertEqual(self.saldo("10001-2"), 974.5)
        self.assertEqual(self.saldo("10002-3"), 325.5)
        self.assertEqual(sistema.agencia.buscar_conta("10001-2").transacoes[-1].getTipo, "SAQUE")
        self.assertEqual(sistema.agencia.buscar_conta("10002-3").transacoes[-1].getTipo, "DEPOSITO")

    def test_painel_da_agencia(self):
        resposta = self.web.get("/agencia")
        texto = resposta.get_data(as_text=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Agência Centro", texto)
        self.assertIn("Rua A, 1", texto)
        self.assertIn("1800.00", texto)    

    def test_lista_para_trocar_de_agencia(self):
        texto = self.pagina("/agencia")
        self.assertIn("Trocar de agência", texto)
        self.assertIn("Agência Sul", texto)
        self.assertIn("Em uso", texto)

    def test_selecionar_agencia(self):
        resposta = self.web.post("/agencia/selecionar", data={"num_agencia": "0002"})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(sistema.agencia.numero, "0002")
        texto = self.pagina("/agencia")
        self.assertIn("200.00", texto)               
        self.assertNotIn("1800.00", texto)

    def test_selecionar_agencia_inexistente(self):
        resposta = self.web.post("/agencia/selecionar", data={"num_agencia": "9999"}, follow_redirects=True)
        self.assertIn("Agência não encontrada.", resposta.get_data(as_text=True))
        self.assertEqual(sistema.agencia.numero, "0001")

    def test_o_resto_do_sistema_enxerga_a_agencia_escolhida(self):
        self.web.post("/agencia/selecionar", data={"num_agencia": "0002"})
        self.assertIn("Carla Dias", self.pagina("/clientes"))
        self.assertNotIn("Ana Araújo", self.pagina("/clientes"))

    def test_pagina_lista_so_poupancas_da_agencia_ativa(self):
        texto = self.pagina("/operacoes/poupanca")
        self.assertIn("10001-2", texto)
        self.assertIn("10003-4", texto)
        self.assertNotIn("10002-3", texto)          
        self.assertNotIn("10004-5", texto)           
        self.assertIn("Ana Araújo", texto)

    def test_rendimento(self):
        texto = self.poupanca()
        self.assertIn("Rendimento aplicado com sucesso.", texto)
        self.assertIn("10.00", texto)
        self.assertIn("1010.00", texto)
        self.assertEqual(self.saldo("10001-2"), 1010.0)

    def test_cpf_sem_pontuacao_tambem_vale(self):
        self.assertIn("Rendimento aplicado com sucesso.", self.poupanca(cpf=ANA_N))

    def test_projecao_nao_altera_o_saldo(self):
        texto = self.poupanca(acao="projecao", meses_decorridos="12")
        self.assertIn("Projeção calculada", texto)
        self.assertIn("60.00", texto)
        self.assertEqual(self.saldo("10001-2"), 1000.0)

    def test_resgate_total(self):
        texto = self.poupanca(acao="resgate", meses_decorridos="")
        self.assertIn("Resgate total realizado.", texto)
        self.assertIn("1000.00", texto)
        self.assertEqual(self.saldo("10001-2"), 0)

    def test_erros_da_poupanca(self):
        self.assertIn("Conta não encontrada.", self.poupanca(num_conta="99999-9"))
        self.assertIn("Conta não encontrada.", self.poupanca(num_conta="10004-5"))   
        self.assertIn("CPF não autorizado.", self.poupanca(cpf=BETO))                
        self.assertIn("A conta informada não é poupança.", self.poupanca(num_conta="10002-3"))
        for meses in ("0", "-2", "abc", ""):
            self.assertIn("Quantidade de meses inválida.", self.poupanca(meses_decorridos=meses))
        self.assertEqual(self.saldo("10001-2"), 1000.0)
        self.assertEqual(self.saldo("10002-3"), 300.0)

    def test_cpf_errado_nao_deixa_resgatar(self):
        self.assertIn("CPF não autorizado.", self.poupanca(acao="resgate", cpf=BETO))
        self.assertEqual(self.saldo("10001-2"), 1000.0)

    def test_iniciar_sistema_carrega_o_arquivo(self):
        pasta = tempfile.mkdtemp()
        try:
            arquivo = os.path.join(pasta, "dados.json")
            salvar_dados(montar_banco(), arquivo)
            sistema.iniciar_sistema(numero_agencia="0002", arquivo=arquivo, registrar_saida=False)
            self.assertEqual([a.numero for a in sistema.agencias], ["0001", "0002"])
            self.assertEqual(sistema.agencia.numero, "0002")

            sistema.iniciar_sistema(arquivo=arquivo, registrar_saida=False)      
            self.assertEqual(sistema.agencia.numero, "0001")
            sistema.iniciar_sistema(numero_agencia="7777", arquivo=arquivo, registrar_saida=False)
            self.assertEqual(sistema.agencia.numero, "0001")                     
        finally:
            shutil.rmtree(pasta)

    def test_iniciar_sistema_sem_arquivo_cria_agencia_em_branco(self):
        pasta = tempfile.mkdtemp()
        try:
            sistema.iniciar_sistema(arquivo=os.path.join(pasta, "nao_existe.json"), registrar_saida=False)
            self.assertEqual(len(sistema.agencias), 1)
            self.assertEqual(sistema.agencia.numero, "0001")
            self.assertEqual(self.web.get("/agencia").status_code, 200)
        finally:
            shutil.rmtree(pasta)


if __name__ == "__main__":
    unittest.main(verbosity=2)