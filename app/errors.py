"""Erros de negócio e de infraestrutura, mapeados para respostas HTTP."""


class AppError(Exception):
    status_code = 400
    code = "ERRO"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class DadosClienteObrigatorios(AppError):  # RN01
    status_code = 422
    code = "DADOS_CLIENTE_OBRIGATORIOS"


class ServicoNaoEncontrado(AppError):  # RN02
    status_code = 422
    code = "SERVICO_NAO_CADASTRADO"


class DataPassada(AppError):  # RN03
    status_code = 422
    code = "DATA_PASSADA"


class ForaDoHorarioDeFuncionamento(AppError):  # RN08 (regra complementar da equipe)
    status_code = 422
    code = "FORA_DO_HORARIO_DE_FUNCIONAMENTO"


class HorarioIndisponivel(AppError):  # RN04
    status_code = 409
    code = "HORARIO_INDISPONIVEL"


class AgendamentoNaoEncontrado(AppError):  # RN05
    status_code = 404
    code = "AGENDAMENTO_NAO_ENCONTRADO"


class AgendamentoJaCancelado(AppError):  # RN05
    status_code = 409
    code = "AGENDAMENTO_JA_CANCELADO"


class FalhaDePersistencia(AppError):
    """Falha de infraestrutura (banco indisponível, lock, timeout...).

    A transação é desfeita e o cliente recebe 503, indicando que pode tentar
    novamente. Nenhum dado parcial deve permanecer gravado (RN07).
    """
    status_code = 503
    code = "SERVICO_INDISPONIVEL"
