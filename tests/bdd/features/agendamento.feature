# language: pt
Funcionalidade: Realizar agendamento de serviços
  Como cliente do AgendaFácil
  Quero agendar um serviço em um horário livre
  Para garantir meu atendimento sem conflitos com outros clientes

  Contexto:
    Dado que o serviço "Corte de cabelo" está cadastrado com duração de 30 minutos

  # Cenário de SUCESSO (RF01, RF02, RF05)
  Cenário: Agendamento realizado com sucesso
    Dado que o horário das "10:00" de amanhã está disponível para o serviço "Corte de cabelo"
    Quando o cliente "Maria Silva" com contato "(11) 99999-0000" solicita o serviço "Corte de cabelo" para amanhã às "10:00"
    Então o sistema deve confirmar o agendamento com status "ATIVO"
    E o agendamento deve terminar às "10:30"
    E o horário das "10:00" de amanhã não deve mais aparecer como disponível para o serviço "Corte de cabelo"

  # Cenário de REGRA DE NEGÓCIO (RN04 - conflito considerando a duração)
  Cenário: Impedir agendamento em horário ocupado
    Dado que existe um agendamento ativo do serviço "Corte de cabelo" para amanhã às "10:00"
    Quando o cliente "João Souza" com contato "joao@email.com" solicita o serviço "Corte de cabelo" para amanhã às "10:15"
    Então o sistema deve rejeitar a solicitação com status HTTP 409
    E deve informar que o horário não está disponível
    E deve existir apenas 1 agendamento ativo

  # Cenário de REGRA DE NEGÓCIO (RN04 - limite: horários adjacentes não conflitam)
  Cenário: Permitir agendamento que começa exatamente quando o anterior termina
    Dado que existe um agendamento ativo do serviço "Corte de cabelo" para amanhã às "10:00"
    Quando o cliente "João Souza" com contato "joao@email.com" solicita o serviço "Corte de cabelo" para amanhã às "10:30"
    Então o sistema deve confirmar o agendamento com status "ATIVO"
    E deve existir apenas 2 agendamentos ativos

  # Cenários de FALHA (RN01, RN02, RN03 e RN08)
  Esquema do Cenário: Rejeitar agendamento que viola regras de validação
    Quando o cliente "<nome>" com contato "<contato>" solicita o serviço "<servico>" para <dia> às "<hora>"
    Então o sistema deve rejeitar a solicitação com status HTTP 422
    E deve informar o erro "<erro>"
    E não deve existir nenhum agendamento cadastrado

    Exemplos:
      | nome        | contato         | servico         | dia    | hora  | erro                             |
      |             | (11) 99999-0000 | Corte de cabelo | amanhã | 10:00 | DADOS_CLIENTE_OBRIGATORIOS       |
      | Maria Silva |                 | Corte de cabelo | amanhã | 10:00 | DADOS_CLIENTE_OBRIGATORIOS       |
      | Maria Silva | (11) 99999-0000 | Tatuagem        | amanhã | 10:00 | SERVICO_NAO_CADASTRADO           |
      | Maria Silva | (11) 99999-0000 | Corte de cabelo | ontem  | 10:00 | DATA_PASSADA                     |
      | Maria Silva | (11) 99999-0000 | Corte de cabelo | amanhã | 17:45 | FORA_DO_HORARIO_DE_FUNCIONAMENTO |
