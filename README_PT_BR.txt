BALDI ONLINE — MASTER SERVER PRONTO PARA HOSPEDAR NO RENDER
==========================================================

O QUE ESTE PACOTE FAZ
- Publica a API de lobby na internet por HTTPS através do Render.
- Lista salas e regiões.
- Registra salas com um endereço IP/domínio e porta.
- Recebe heartbeat a cada 15 segundos do host e remove salas antigas.
- Mantém o token de administração da sala privado; ele não aparece na lista pública.

IMPORTANTE: este serviço é SOMENTE o catálogo/lobby. Ele NÃO retransmite o tráfego ENet da partida.
Jogadores em redes diferentes ainda precisarão de um servidor de jogo publicamente alcançável
ou de um relay UDP. O endereço 192.168.x.x é privado e não funciona como endereço mundial.

ARQUIVOS
- master_server.py  = código do Master Server
- render.yaml       = configuração de implantação automática
- smoke_test.py     = teste simples para o serviço publicado

PASSO A PASSO PARA HOSPEDAR
1. Extraia este ZIP no computador.
2. Crie um repositório novo no GitHub. Coloque SOMENTE estes arquivos na raiz do repositório:
   master_server.py, render.yaml, README_PT_BR.txt e smoke_test.py.
3. No Render, crie um Blueprint e conecte esse repositório.
   O Render vai ler o render.yaml e preparar um serviço Web Python gratuito.
4. Confirme a criação. Quando o deploy terminar, o Render mostrará um endereço parecido com:
   https://baldi-online-lobby-xxxx.onrender.com
5. Teste no navegador:
   https://SEU-ENDERECO.onrender.com/health
   https://SEU-ENDERECO.onrender.com/regions
   https://SEU-ENDERECO.onrender.com/rooms
6. O endpoint /health deve retornar JSON com "ok": true.

COMO APONTAR O GODOT PARA O LOBBY PÚBLICO
No projeto Godot, abra scripts/menu.gd e localize:
const MASTER_SERVER_URL := "http://127.0.0.1:8099"

Troque somente o endereço entre aspas pelo endereço HTTPS real que o Render forneceu, por exemplo:
const MASTER_SERVER_URL := "https://baldi-online-lobby-xxxx.onrender.com"

Não inclua /health, /rooms ou uma barra final. Use somente a URL base HTTPS.
Depois salve, exporte/instale o jogo novamente e teste o botão BUSCAR.

TESTAR COM smoke_test.py
No computador, com Python instalado, execute:
python smoke_test.py https://SEU-ENDERECO.onrender.com

LIMITAÇÕES DO PLANO GRATUITO DO RENDER
- O serviço gratuito pode dormir após 15 minutos sem tráfego e levar cerca de um minuto para acordar.
- O armazenamento em memória é apagado quando o serviço reinicia/dorme/reimplanta; as salas terão de ser registradas novamente.
- Para um lobby que responda sem espera e com disponibilidade contínua, será necessário um plano sempre ativo.

SEGURANÇA E PRIVACIDADE
- Não coloque senhas, tokens pessoais ou credenciais em arquivos do projeto.
- O token de uma sala é secreto e só é usado pelo host para heartbeat e remoção.
- Este é um backend inicial para testes/hobby; antes de abrir para muitos jogadores, precisa de persistência,
  autenticação/limites mais fortes, monitoramento e testes de carga.

SOBRE JOGAR ENTRE PAÍSES
Ter a API HTTPS online apenas faz a lista de salas ficar acessível mundialmente.
Para entrar numa partida, o campo address/port da sala também precisa apontar para um host ENet acessível
pela internet. Um celular atrás de NAT/CGNAT geralmente não consegue hospedar uma partida pública só
informando seu IP privado. O próximo trabalho técnico será preparar servidores ENet dedicados ou relay UDP.
