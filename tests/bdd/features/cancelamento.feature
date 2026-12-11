# language: pt
Funcionalidade: Cancelar agendamento
  Como cliente do AgendaFácil
  Quero cancelar um agendamento
  Para liberar o horário quando não puder comparecer

  Contexto:
    Dado que o serviço "Corte de cabelo" está cadastrado com duração de 30 minutos

  # Cenário de SUCESSO + REGRA DE NEGÓCIO (RF04, RN06)
  Cenário: Cancelar agendamento libera o horário
    Dado que existe um agendamento ativo do serviço "Corte de cabelo" para amanhã às "10:00"
    Quando o cliente solicita o cancelamento desse agendamento
    Então o sistema deve atualizar o status do agendamento para "CANCELADO"
    E o horário das "10:00" de amanhã deve voltar a aparecer como disponível para o serviço "Corte de cabelo"
    E um novo cliente deve conseguir agendar o serviço "Corte de cabelo" para amanhã às "10:00"

  # Cenário de FALHA (RN05 - não cancelar duas vezes)
  Cenário: Impedir o cancelamento de um agendamento já cancelado
    Dado que existe um agendamento do serviço "Corte de cabelo" para amanhã às "10:00" que já foi cancelado
    Quando o cliente solicita o cancelamento desse agendamento
    Então o sistema deve rejeitar a solicitação com status HTTP 409
    E deve informar o erro "AGENDAMENTO_JA_CANCELADO"

  # Cenário de FALHA (RN05 - agendamento inexistente)
  Cenário: Impedir o cancelamento de um agendamento inexistente
    Quando o cliente solicita o cancelamento do agendamento 999
    Então o sistema deve rejeitar a solicitação com status HTTP 404
    E deve informar o erro "AGENDAMENTO_NAO_ENCONTRADO"
