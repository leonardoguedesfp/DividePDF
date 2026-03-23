# Guia Completo de Instalação e Uso — Divisor de PDF

Este guia foi escrito para quem **nunca** mexeu com programação. Siga cada passo na ordem, sem pular nenhum.

---

## ETAPA 1: Instalar o Python

O Python é o programa que faz o Divisor de PDF funcionar. Você só precisa instalá-lo **uma vez**.

### Passo 1.1 — Baixar o instalador

1. Abra o navegador (Chrome, Edge, etc.)
2. Acesse: **https://www.python.org/downloads/**
3. Vai aparecer um botão grande e amarelo escrito **"Download Python 3.x.x"** (o número pode variar, ex: 3.12.4)
4. **Clique nesse botão** e aguarde o download terminar
5. O arquivo baixado terá um nome parecido com `python-3.12.4-amd64.exe` e estará na sua pasta de **Downloads**

### Passo 1.2 — Executar o instalador

1. Vá até a pasta de **Downloads** e dê **duplo clique** no arquivo que você baixou
2. Vai abrir uma janela do instalador do Python
3. **ATENÇÃO — PASSO MAIS IMPORTANTE:**
   - Na parte de **baixo** da janela, você verá uma caixinha escrita **"Add python.exe to PATH"**
   - **Marque essa caixinha** (clique nela para aparecer o ✔)
   - Se você esquecer esse passo, o Divisor de PDF **não vai funcionar**
4. Agora clique em **"Install Now"** (o botão grande no centro)
5. Aguarde a instalação (leva de 1 a 3 minutos)
6. Quando aparecer **"Setup was successful"**, clique em **"Close"**

### Passo 1.3 — Verificar se o Python foi instalado corretamente

1. Pressione as teclas **Windows + R** ao mesmo tempo (a tecla Windows é aquela com o símbolo ⊞)
2. Vai abrir uma janelinha chamada "Executar"
3. Digite **cmd** e pressione **Enter**
4. Vai abrir uma janela preta chamada "Prompt de Comando"
5. Digite o seguinte comando e pressione **Enter**:
   ```
   python --version
   ```
6. Deve aparecer algo como: `Python 3.12.4`
   - Se apareceu, **parabéns, o Python está instalado!**
   - Se apareceu um erro ou "não reconhecido como comando", **volte ao Passo 1.2** e verifique se você marcou a caixinha "Add python.exe to PATH". Desinstale o Python pelo Painel de Controle e refaça a instalação.

**Pode fechar a janela preta por enquanto.**

---

## ETAPA 2: Baixar o Divisor de PDF

### Passo 2.1 — Baixar o projeto

1. Acesse o repositório do projeto no GitHub (o link será fornecido pelo time)
2. Na página do repositório, procure o botão verde escrito **"<> Code"**
3. Clique nele → vai aparecer um menu
4. Clique em **"Download ZIP"**
5. Aguarde o download terminar — o arquivo se chamará algo como `DividePDF-main.zip`

### Passo 2.2 — Extrair o ZIP

1. Vá até a pasta de **Downloads**
2. Encontre o arquivo `DividePDF-main.zip`
3. Clique com o **botão direito** do mouse sobre o arquivo
4. Clique em **"Extrair tudo..."** (ou "Extract all..." se o Windows estiver em inglês)
5. Na janela que aparecer, escolha onde quer salvar. Sugestão: **Área de Trabalho**
   - Para isso, altere o campo de destino para: `C:\Users\SeuNome\Desktop\DividePDF`
   - (Substitua `SeuNome` pelo nome do seu usuário no Windows)
6. Clique em **"Extrair"**
7. Agora você tem uma pasta chamada **DividePDF** na sua Área de Trabalho

### Passo 2.3 — Verificar o conteúdo da pasta

Abra a pasta **DividePDF**. Dentro dela, você deve ver estes arquivos:

- `main.py`
- `gui.py`
- `splitter.py`
- `utils.py`
- `requirements.txt`
- `build.bat`
- Uma pasta chamada `tests`

Se você vê esses arquivos, está tudo certo. Se dentro da pasta houver **outra pasta** com o mesmo nome, entre nessa pasta interna — os arquivos estarão lá.

---

## ETAPA 3: Instalar as dependências do projeto

"Dependências" são bibliotecas (programas auxiliares) que o Divisor de PDF precisa para funcionar.

### Passo 3.1 — Abrir o Prompt de Comando na pasta do projeto

1. Abra a pasta **DividePDF** no Explorador de Arquivos
2. Clique na **barra de endereço** no topo da janela (onde aparece o caminho da pasta, ex: `C:\Users\SeuNome\Desktop\DividePDF`)
3. Apague tudo que estiver escrito ali
4. Digite **cmd** e pressione **Enter**
5. Vai abrir o Prompt de Comando (janela preta) já dentro da pasta correta
6. Você verá algo como:
   ```
   C:\Users\SeuNome\Desktop\DividePDF>
   ```

### Passo 3.2 — Instalar as dependências

1. No Prompt de Comando que acabou de abrir, digite o seguinte comando e pressione **Enter**:
   ```
   pip install -r requirements.txt
   ```
2. Vai aparecer um monte de texto rolando na tela — **isso é normal**
3. Aguarde até que o processo termine (pode levar de 1 a 5 minutos dependendo da internet)
4. Quando terminar, a última linha será algo como:
   ```
   Successfully installed customtkinter-5.x.x pypdf-x.x.x ...
   ```
5. Se apareceu "Successfully installed", está tudo certo!

**Se deu erro:** verifique se o Python foi instalado corretamente (Passo 1.3) e se você está na pasta correta.

---

## ETAPA 4: Rodar o Divisor de PDF

### Passo 4.1 — Iniciar o aplicativo

1. No mesmo Prompt de Comando (janela preta), digite:
   ```
   python main.py
   ```
2. Pressione **Enter**
3. Em alguns segundos, a janela do **Divisor de PDF** vai aparecer na sua tela
4. A janela preta vai ficar aberta atrás — **não feche ela** enquanto estiver usando o aplicativo

### Passo 4.2 — Usar o aplicativo

#### Selecionar os PDFs:
1. Clique no botão **"Selecionar PDF(s)"**
2. Vai abrir a janela padrão do Windows para escolher arquivos
3. Navegue até a pasta onde estão seus PDFs
4. Para selecionar **vários PDFs de uma vez**: segure a tecla **Ctrl** e clique em cada arquivo desejado
5. Clique em **"Abrir"**
6. Os arquivos aparecerão na lista, mostrando o **nome**, **tamanho** e **número de páginas** de cada um

#### Remover arquivos da lista:
- Para remover um arquivo específico: clique no **✕** ao lado dele
- Para limpar toda a lista: clique em **"Limpar lista"**

#### Configurar o tamanho máximo por parte:
1. No campo numérico, está escrito **25** por padrão
2. Ao lado, há um seletor com **MB** escolhido
3. Isso significa que cada parte terá **no máximo 25 MB**
4. Se quiser alterar:
   - Apague o número e digite outro (ex: **10** para partes de 10 MB)
   - Ou mude a unidade clicando no seletor (KB, MB ou GB)
5. **Dica para envio ao Claude:** use **25 MB** (o padrão), que é abaixo do limite de upload

#### Dividir:
1. Clique no botão **"Dividir"**
2. Uma barra de progresso aparecerá mostrando o andamento
3. **Não feche o aplicativo** durante o processamento
4. Quando terminar, aparecerá um resumo mostrando:
   - Quantas partes foram geradas para cada PDF
   - O tamanho de cada parte
   - Eventuais avisos (ex: página muito grande)

#### Abrir a pasta com os arquivos gerados:
1. Após a divisão, aparecerá um botão **"Abrir pasta"**
2. Clique nele para abrir a pasta onde as partes foram salvas
3. As partes estarão **na mesma pasta** do PDF original
4. Os nomes seguem o padrão: `NomeDoArquivo_parte1.pdf`, `NomeDoArquivo_parte2.pdf`, etc.

### Passo 4.3 — Fechar o aplicativo

1. Feche a janela do Divisor de PDF normalmente (clicando no **X**)
2. Feche a janela preta do Prompt de Comando

---

## ETAPA 5 (Opcional): Criar um executável (.exe)

Se você quiser abrir o Divisor de PDF com **duplo clique**, sem precisar do Prompt de Comando, siga estes passos:

### Passo 5.1 — Gerar o .exe

1. Abra o Prompt de Comando na pasta do projeto (igual ao Passo 3.1)
2. Digite o seguinte comando e pressione **Enter**:
   ```
   pyinstaller --onefile --windowed --name "DivisorPDF" main.py
   ```
3. Vai aparecer muito texto na tela — **isso é normal** e pode demorar de 2 a 5 minutos
4. Quando terminar, aparecerá algo como: `completed successfully`

### Passo 5.2 — Encontrar o .exe

1. Dentro da pasta do projeto, foi criada uma nova pasta chamada **dist**
2. Abra a pasta `dist`
3. Dentro dela está o arquivo **DivisorPDF.exe**
4. Você pode **copiar** esse arquivo para qualquer lugar (Área de Trabalho, Documentos, etc.)

### Passo 5.3 — Usar o .exe

1. Dê **duplo clique** em **DivisorPDF.exe**
2. O aplicativo abrirá diretamente, sem Prompt de Comando
3. Se o Windows SmartScreen mostrar um aviso ("O Windows protegeu seu computador"):
   - Clique em **"Mais informações"**
   - Depois clique em **"Executar assim mesmo"**
   - Isso acontece porque o executável não possui assinatura digital — é seguro

### Passo 5.4 — Criar um atalho na Área de Trabalho

1. Clique com o **botão direito** no arquivo **DivisorPDF.exe**
2. Clique em **"Enviar para"** → **"Área de Trabalho (criar atalho)"**
3. Agora você tem um atalho na Área de Trabalho para abrir o aplicativo a qualquer momento

---

## Solução de Problemas

### "python não é reconhecido como comando"
- O Python não foi adicionado ao PATH durante a instalação
- **Solução:** desinstale o Python (Painel de Controle → Programas → Desinstalar) e reinstale seguindo o Passo 1.2, marcando a caixa "Add python.exe to PATH"

### "pip não é reconhecido como comando"
- Mesma causa do problema acima — siga a mesma solução

### A janela do aplicativo não abre
- Verifique se as dependências foram instaladas (Passo 3.2)
- Tente rodar novamente: `python main.py`
- Se aparecer um erro em vermelho na janela preta, copie o texto e envie para suporte

### O .exe é bloqueado pelo antivírus
- Alguns antivírus bloqueiam executáveis gerados pelo PyInstaller
- **Solução:** adicione o arquivo `DivisorPDF.exe` como exceção no seu antivírus

### O PDF não divide / dá erro
- Verifique se o PDF não está protegido por senha
- Verifique se o PDF não está corrompido (tente abrir no Adobe Reader)
- Verifique se a pasta onde o PDF está permite gravação de arquivos
