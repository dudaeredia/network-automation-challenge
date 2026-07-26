# 🔧 Automação de Switch Cisco — Configuração de VLANs

Automação de rede que aplica, salva, faz backup e **valida** configurações de VLAN e hostname em um switch Cisco real, através de uma interface gráfica (Tkinter) que se comunica com o equipamento via SSH utilizando **Netmiko**.

Este projeto foi desenvolvido como parte de um desafio técnico, testado em **bancada com switch físico** (não em simulador Packet Tracer/GNS3), o que exigiu tratamento adicional de robustez de conexão, parsing de saída de CLI real e validação pós-configuração.

![Interface principal](evidencias/02-interface-inicial-1.png)

---

## 🎥 Vídeo de demonstração

Assista à demonstração completa do projeto em funcionamento — aplicação de VLANs e hostname, backup da configuração, validação e teste do alerta de divergência:

**[▶ Assistir no YouTube](https://youtu.be/rUJJ8u32ADc)**

> O vídeo não é versionado neste repositório por exceder o limite de 100MB do GitHub.

---

## 📌 Descrição geral

O projeto é dividido em duas camadas:

- **Backend** (`configure_switch.py`, `backup_switch.py`, `validation.py`): scripts Python que usam Netmiko para abrir uma sessão SSH com o switch e executar, via linha de comando, as tarefas de configuração, backup e validação.
- **Frontend** (`app.py`): interface gráfica em Tkinter que coleta os dados do usuário (VLANs, hostname), dispara essas funções em segundo plano (thread separada, para não travar a tela durante a conexão SSH) e exibe o resultado em tempo real através de indicadores de status e um console de log.

### Funcionalidades

| Funcionalidade | Onde está implementada |
|---|---|
| Cadastro de VLANs (ID + nome), com suporte a adicionar mais além das 3 obrigatórias | `app.py` |
| Configuração de hostname customizável | `app.py` + `configure_switch.py` |
| Aplicação da configuração no switch via Netmiko | `configure_switch.py` |
| Salvar configuração na NVRAM (`write memory`) | `configure_switch.py` |
| Backup da running-config em arquivo local, nomeado com hostname + data/hora | `backup_switch.py` |
| Validação pós-configuração, com alerta de divergência | `validation.py` |
| Feedback visual (status por etapa + console de log) | `app.py` |

---

## 🗂️ Estrutura do repositório

```
network-automation-p1/
├── app.py                  # Interface gráfica (Tkinter)
├── config.py                # Dados de conexão do switch (IP, usuário, senha)
├── configure_switch.py      # Aplica VLANs + hostname e salva na NVRAM
├── backup_switch.py         # Realiza backup da running-config
├── validation.py            # Valida hostname e VLANs aplicadas
├── requirements.txt          # Dependências do projeto
├── backups/                  # Arquivos de backup gerados (.cfg)
└── evidencias/                # Capturas de tela e vídeo de demonstração
```

---

## ⚙️ Pré-requisitos

- Python 3.9 ou superior
- Um switch Cisco acessível via SSH na rede (testado em bancada física)
- Acesso de rede entre o computador e o switch (a interface de gerência do switch precisa estar em uma VLAN/IP alcançável, com SSH habilitado e usuário configurado)

---

## 📦 Instalação

Clone o repositório e instale as dependências:

```bash
git clone https://github.com/dudaeredia/network-automation-p1.git
cd network-automation-p1
pip install -r requirements.txt
```

> O Tkinter já vem incluído na instalação padrão do Python na maioria dos sistemas. Caso não esteja disponível (comum em algumas distribuições Linux), instale com `sudo apt install python3-tk`.

### Configurando a conexão com o switch

Edite o arquivo `config.py` com os dados reais do seu switch:

```python
SWITCH = {
    "device_type": "cisco_ios",
    "host": "192.168.200.2",
    "username": "admin",
    "password": "sua_senha",
    "secret": "sua_senha_enable",
}
```

> ⚠️ **Nota de segurança:** `config.py` está no repositório apenas para fins de demonstração deste desafio técnico, com credenciais de um ambiente de laboratório isolado. Em um cenário de produção, essas credenciais não deveriam ser versionadas — o ideal seria carregá-las de variáveis de ambiente ou de um arquivo `config.local.py` (já listado no `.gitignore`).

> 🔁 **Reprodutibilidade:** para rodar este projeto contra qualquer outro switch (físico ou simulado em Packet Tracer/GNS3), basta alterar `host`, `username`, `password` e `secret` em `config.py` com os dados do ambiente de destino. `device_type: "cisco_ios"` é compatível com a grande maioria dos switches Cisco Catalyst — o requisito é que o SSH esteja habilitado no equipamento com esse usuário e senha configurados.

---

## ▶️ Como executar

Com o switch ligado e acessível na rede, rode:

```bash
python app.py
```

Isso abre a interface gráfica (maximizada por padrão). Nenhum comando é enviado ao switch apenas por abrir o programa — toda ação depende de clique explícito nos botões.

---

## 🖱️ Como interagir com o frontend

A tela é dividida em duas colunas:

**Coluna esquerda** (rolável — use a rodinha do mouse se a janela for pequena):
1. **Conexão com o Switch** — mostra o IP/usuário definidos em `config.py` (somente leitura).
2. **VLANs a Configurar** — já vem preenchido com as 3 VLANs exigidas (10/VLAN_DADOS, 20/VLAN_VOZ, 50/VLAN_SEGURANCA), mas todos os campos são editáveis, e é possível adicionar mais VLANs com o botão **"+ Adicionar VLAN"**.
3. **Hostname do Switch** — campo de texto, pré-preenchido com `SWITCH_AUTOMATIZADO`.
4. **Ações** — os botões que efetivamente executam algo no switch:
   - **▶ Aplicar Configuração** — conecta via SSH, aplica hostname + VLANs e salva na NVRAM.
   - **💾 Executar Backup** — conecta e salva a running-config atual em `backups/`.
   - **✔ Validar Configuração** — conecta e compara o que está no switch com o que está preenchido na tela no momento do clique, emitindo alerta em caso de divergência.
   - **⚡ Executar Tudo** — roda as três ações acima em sequência.

**Coluna direita:**
- **Status das Operações** — indicador colorido por etapa (cinza = aguardando, amarelo = executando, verde = sucesso, vermelho = falhou).
- **Console de Saída** — log em tempo real de cada ação, com timestamp.

---

## 🔍 Como testar o alerta de divergência

A validação sempre compara o switch contra os valores **preenchidos na tela no momento do clique** em "Validar Configuração" — não contra um padrão fixo. Para observar o alerta funcionando:

1. Clique em **Aplicar Configuração** com os valores corretos.
2. Altere manualmente uma VLAN direto na CLI do switch (fora do script), por exemplo:
   ```
   configure terminal
   vlan 10
   name VLAN_ERRADA
   ```
3. Volte à interface **sem alterar os campos** e clique apenas em **Validar Configuração**.
4. O script detecta a divergência e exibe um alerta (`messagebox`) com a lista de inconsistências encontradas, além de registrar no console.

---

## 🧠 Notas de implementação

- **Threads + Queue:** cada ação de rede roda em uma `threading.Thread` separada, pois o Netmiko bloqueia a execução enquanto está conectado via SSH. A comunicação de volta para a interface é feita por uma `queue.Queue`, verificada a cada 150ms — essa é a forma segura de atualizar widgets Tkinter a partir de outra thread, evitando que a janela fique "Não Responde" durante a conexão.
- **Parsing resiliente de CLI:** a validação usa `show run | include ^hostname` (com âncora de início de linha) em vez de `include hostname`, evitando falsos positivos ao capturar outras linhas do running-config que também contenham a palavra "hostname". As VLANs são lidas de `show vlan brief` e organizadas em um dicionário `{id: nome}` antes da comparação.
- **Logs de diagnóstico:** durante a validação, o script imprime no terminal linhas `[DEBUG]` com o valor esperado vs. o valor lido do switch, tanto para o hostname quanto para cada VLAN — útil para auditar exatamente o que foi comparado.
- **Backup nomeado:** o arquivo de backup é salvo como `backups/<hostname>_<data>_<hora>.cfg`, com o hostname lido diretamente do switch no momento do backup (não do campo da tela).
- **Testado em ambiente físico:** diferente de um teste em simulador, a automação aqui lida com timeouts reais de rede, tempo de resposta do `write memory` e a saída literal da CLI do switch — por isso o uso de `read_timeout` estendido nos comandos mais demorados.

---

## 📄 Evidência de backup

O arquivo de backup gerado durante os testes está disponível em [`backups/`](./backups/), nomeado conforme o padrão `<hostname>_<data>_<hora>.cfg`.

---

## 🖼️ Evidências de funcionamento

Todas as capturas de tela e o vídeo de demonstração estão na pasta [`evidencias/`](./evidencias/):

| Evidência | Arquivo |
|---|---|
| CLI do switch antes de qualquer configuração (estado inicial) | `evidencias/01-switch-sem-config.png` |
| Interface gráfica após abrir o app | `evidencias/02-interface-inicial-1.png` |
| Interface gráfica — visão complementar | `evidencias/03-interface-inicial-2.png` |
| Console mostrando configuração aplicada com sucesso | `evidencias/04-configuracao-aplicada.png` |
| Console mostrando backup aplicado com sucesso | `evidencias/05-backup-aplicado.png` |
| Arquivo de backup (.cfg) salvo localmente | `evidencias/06-arquivo-bkp-salvo.png` |
| Validação sem divergências (configuração OK) | `evidencias/07-validacao-ok.png` |
| CLI do switch — `show vlan brief` com as VLANs criadas | `evidencias/08-cli-show-vlan-brief.png` |
| CLI do switch — alteração manual de VLAN (usada para testar o alerta) | `evidencias/09-alteracao-vlan-cli.png` |
| Validação detectando e alertando divergência | `evidencias/10-validacao-divergencia.png` |
| Vídeo de demonstração completa | [Assistir no YouTube](https://youtu.be/rUJJ8u32ADc) |

---

## 🤖 Uso de IA

Ferramentas de IA (Claude Code) foram utilizadas como apoio durante a criação e o desenvolvimento deste projeto — na estruturação do código, revisão de boas práticas e organização desta documentação. As decisões de arquitetura, os testes em bancada com o switch físico e a validação funcional foram conduzidos e revisados pelo autor.

---

## 🌱 Controle de versão

O histórico de commits deste repositório documenta a evolução incremental do projeto: implementação do backend (configuração, backup e validação), depois a interface gráfica, ajustes de usabilidade (rolagem da tela, separação da ação de salvar) e correção do bug de parsing na validação. Veja o histórico completo em `git log --oneline`.
