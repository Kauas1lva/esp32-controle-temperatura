# ESP32 Temperature Control System

Sistema embarcado de controle de temperatura utilizando um microcontrolador ESP32 e um controlador PI digital.

## Sobre o projeto

O projeto implementa um sistema de controle em malha fechada, utilizando um controlador PI discretizado pelo método de Tustin.

O firmware é executado em uma placa ESP32 e utiliza modelos matemáticos virtuais para representar a planta térmica, o sensor de temperatura e o atuador (ventoinha).

Os dados de funcionamento são transmitidos pela comunicação serial para monitoramento, registro e análise no computador.

## Tecnologias utilizadas

- C++
- ESP32
- Arduino Framework
- PlatformIO
- Python
- Comunicação Serial
- PWM
- Controlador PI

## Estrutura do projeto

- `include/`: implementação do núcleo de controle e modelos.
- `src/`: código principal executado no ESP32.
- `tools/`: scripts Python para registro, análise e visualização dos dados.
- `host/`: implementação para execução e simulação no computador.
- `platformio.ini`: configuração do projeto.

## Funcionalidades

- Implementação de controlador PI digital.
- Discretização pelo método de Tustin.
- Execução periódica do controle no ESP32.
- Geração de sinal PWM.
- Modelagem virtual da planta térmica.
- Simulação de sensor com ruído e quantização.
- Comunicação serial para monitoramento.
- Registro de dados em arquivos CSV.
- Análise dos resultados e geração de gráficos.
- Implementação de mecanismo anti-windup.

## Execução

1. Instale o Visual Studio Code.
2. Instale a extensão PlatformIO IDE.
3. Abra a pasta do projeto no VS Code.
4. Conecte a placa ESP32 ao computador.
5. Compile e envie o firmware utilizando o PlatformIO.
6. Utilize os scripts disponíveis em `tools/` para registrar e analisar os dados.

## Observação

O ESP32 é utilizado como hardware físico para execução do controlador e dos modelos matemáticos. A planta térmica, o sensor e o atuador são representados por modelos virtuais executados no próprio microcontrolador.

## Autor

Projeto acadêmico desenvolvido no curso de Engenharia da Computação.
