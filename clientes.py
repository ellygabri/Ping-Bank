from contas import Conta


#Função de apoio para retirar pontos, traço e espaços do CPF
def normalizar_cpf(cpf):
    if not isinstance(cpf, str):
        return ""

    cpf_normalizado = ""

    for caractere in cpf:
        if caractere != "." and caractere != "-" and not caractere.isspace():
            cpf_normalizado = cpf_normalizado + caractere

    return cpf_normalizado

#Classe responsável por representar um cliente do banco
class Cliente:
    def __init__(self, nome, cpf, telefone, email):
        self.nome = nome
        self.cpf = normalizar_cpf(cpf)
        self.telefone = telefone
        self.email = email
        self._agencia = None
        self.contas = []
        self.historico = []
        #Não permite criar um cliente com CPF inválido
        if not self.validar_cpf():
            raise ValueError("CPF inválido.")
        
        #Garantindo que todos os dados obrigatórios tenham sido preenchidos
        if not all(isinstance(campo, str) and campo.strip() for campo in (nome, telefone, email)):
            raise ValueError("Todos os campos do cliente são obrigatórios.")

    #Método responsável por validar o CPF do cliente
    def validar_cpf(self):
        cpf = self.cpf

        #Verificando se o CPF possui 11 digitos, como é o padrão
        if len(cpf) != 11:
            return False

        #Verificando se todos os caracteres são números
        numeros = "0123456789"

        for caractere in cpf:
            if caractere not in numeros:
                return False

        #Verificando se todos os números do CPF são iguais
        todos_iguais = True

        for i in range(1, len(cpf)):
            if cpf[i] != cpf[0]:
                todos_iguais = False

        if todos_iguais == True:
             return False
        
        # Cálculo do primeiro dígito verificador
        soma = 0
        peso = 10

        for i in range(9):
             soma += int(cpf[i]) * peso
             peso -= 1

        resto = soma % 11

        if resto < 2:
            primeiro_digito = 0

        else:
            primeiro_digito = 11 - resto 

        if primeiro_digito != int(cpf[9]):
           return False
        
        # Cálculo do segundo dígito verificador
        soma = 0
        peso = 11

        for i in range(10):
            soma += int(cpf[i]) * peso
            peso -= 1

        resto = soma % 11

        if resto < 2:
            segundo_digito = 0

        else:
            segundo_digito = 11 - resto

        if segundo_digito != int(cpf[10]):
            return False

        return True

    #Adiciona uma conta à lista de contas do cliente e garante que duas contas não possuam o mesmo número
    def adicionar_conta(self, conta):
        if not isinstance(conta, Conta) or conta._titular is not None or not conta.numero:
            return False

        if self._agencia is not None:
            if conta.agencia is not None and conta.agencia is not self._agencia:
                return False
            if self._agencia.buscar_conta(conta.numero) is not None:
                return False

        for conta_cadastrada in self.contas:
            if conta_cadastrada.numero == conta.numero:
                return False

        self.contas.append(conta)
        conta._titular = self
        if self._agencia is not None:
            conta.agencia = self._agencia

        return True
    
    #Método responsável por editar os dados do cliente
    def atualizar_cadastro(self, nome, telefone, email):
        if not all(isinstance(campo, str) and campo.strip() for campo in (nome, telefone, email)):
            raise ValueError("As informações não podem ser vazias.")
        self.nome = nome.strip()
        self.telefone = telefone.strip()
        self.email = email.strip()

    #Remove uma conta do cliente a partir do número da conta
    def remover_conta(self, numero_conta):
        conta_remover = None

        for conta in self.contas:
            if conta.numero == str(numero_conta).strip():
                conta_remover = conta
        
        if conta_remover is None:
            return False
        
        self.contas.remove(conta_remover)
        conta_remover._titular = None
        conta_remover.agencia = None

        return True

    #Retorna as contas pertencentes ao cliente
    def get_contas(self):
        return self.contas