# Subir o Santuário (Edda) no Render

O site sai do PythonAnywhere e vai para o Render. O projeto já está pronto para isso: `render.yaml`,
`build.sh`, `start.sh` e `requirements.txt` ficam na raiz do repositório.

**Antes de tudo:** esta versão não sobe sem a variável `SECRET_KEY`. Não dê `git pull` no PythonAnywhere
com ela, senão o site de lá para. O PythonAnywhere fica como está até o Render funcionar.

## Quanto custa

O `render.yaml` pede o plano **Starter** com **1 GB de disco**: cerca de US$ 7 por mês, mais uns
centavos do disco. Confira o valor de hoje na página de preços do Render antes de confirmar.

O plano grátis não serve para este site:

- o serviço grátis dorme depois de 15 minutos parado e demora cerca de 1 minuto para acordar;
- os arquivos gravados somem (banco SQLite e imagens enviadas);
- o Postgres grátis é apagado depois de 30 dias;
- disco só existe em plano pago.

Se um dia quiser tentar de graça mesmo assim, veja "Sem disco" no fim.

## 1. Guardar os dados do PythonAnywhere

Na aba **Files** do PythonAnywhere, baixe para o seu computador:

1. `SantuarioVital/medsystem/db.sqlite3` (o banco inteiro: contas, fichas, livros, tudo).
2. A pasta `SantuarioVital/medsystem/media`. Para baixar de uma vez, abra um console Bash lá e rode
   `cd ~/SantuarioVital/medsystem && zip -r media.zip media`, depois baixe o `media.zip` e extraia.

Guarde uma cópia desses dois em lugar seguro. Eles são o backup.

## 2. Criar o serviço

1. Crie a conta em render.com entrando com o GitHub.
2. **New > Blueprint**, escolha o repositório `AgnesGB/SantuarioVital` e a branch `teorias`.
3. O Render lê o `render.yaml` e mostra o serviço `santuario-edda` com o disco `dados`.
4. Ele pede duas variáveis (as duas podem ficar vazias):
   - `CODIGO_CONVITE`: se preencher, só cria conta quem digitar esse código. Recomendo preencher.
   - `LINGUA_IA_CHAVE`: a chave do Gemini do tradutor da Língua Antiga, se você usa a do servidor.
5. Confirme. O primeiro deploy leva alguns minutos e sobe com o banco vazio.

A `SECRET_KEY` é gerada pelo próprio Render. O endereço `santuario-edda.onrender.com` entra sozinho nos
domínios aceitos.

## 3. Levar os dados para o disco

O disco fica em `/var/dados` e só existe com o site rodando. O envio é por `scp`:

1. No seu computador (PowerShell), crie uma chave se ainda não tiver: `ssh-keygen -t ed25519`
2. No Render, **Account Settings > SSH Public Keys**, cole o conteúdo de
   `C:\Users\<você>\.ssh\id_ed25519.pub`.
3. Na página do serviço, em **Connect > SSH**, copie o endereço (algo como
   `srv-xxxx@ssh.virginia.render.com`).
4. Envie o banco e as imagens (troque o endereço pelo seu):

   ```
   scp -s db.sqlite3 srv-xxxx@ssh.virginia.render.com:/var/dados/db.sqlite3
   scp -s -r media srv-xxxx@ssh.virginia.render.com:/var/dados/
   ```

5. No Render, **Manual Deploy > Restart service**. Ao subir, o site atualiza o banco sozinho
   (`migrate`) e carrega o catálogo de magias se ele estiver vazio.

Depois disso, entre com a sua conta de sempre. Todo mundo precisa fazer login de novo uma vez (a chave
secreta mudou); as senhas continuam as mesmas.

## 4. Conferir e desligar o antigo

- Entre, abra uma ficha, um livro com imagem e o Grimório.
- Crie uma conta de teste (com o código de convite, se definiu) e apague depois.
- Quando estiver tudo certo, desative o app na aba **Web** do PythonAnywhere.

## Dia a dia

- **Atualizar o site:** `git push` na branch `teorias`. O Render faz o deploy sozinho.
- **Comandos no servidor:** aba **Shell** do serviço, dentro de `medsystem`
  (por exemplo `python manage.py importar_sistema` para recarregar o catálogo da ficha).
- **Backup:** `scp -s srv-xxxx@ssh.virginia.render.com:/var/dados/db.sqlite3 backup.sqlite3`
- **Senha esquecida:** no Início, menu de três pontinhos do membro > "Gerar link de senha nova".
  Mande o link para a pessoa em conversa privada; vale 1 dia e funciona uma vez.

## Rodar na sua máquina

Nada muda: `python manage.py runserver` dentro de `medsystem`. Rodando pelo `manage.py` e sem
`SECRET_KEY`, o projeto entra sozinho em modo de desenvolvimento.

## Mudar o visual (CSS)

O site não compila mais o Tailwind no navegador. O CSS é um arquivo pronto,
`medsystem/core/static/core/site.css`, gerado pela pasta `estilo/`. Depois de usar uma classe nova
do Tailwind num template:

```
cd estilo
npm install
npm run css
```

e commite o `site.css` junto. O Render não precisa de Node.

## Variáveis de ambiente

| Variável | Para quê |
| --- | --- |
| `SECRET_KEY` | Obrigatória. O Render gera. |
| `DADOS_DIR` | Pasta do disco (`/var/dados`): guarda o SQLite e os uploads. |
| `ALLOWED_HOSTS` | Só se usar domínio próprio: domínios separados por vírgula. |
| `CODIGO_CONVITE` | Opcional. Com ela, criar conta exige o código. |
| `LINGUA_IA_CHAVE` | Opcional. Chave da IA do tradutor. |
| `DATABASE_URL` | Opcional. Usa Postgres em vez do SQLite. |
| `CLOUDINARY_URL` | Opcional. Guarda os uploads no Cloudinary em vez do disco. |

## Sem disco (não testado)

O projeto aceita `DATABASE_URL` (Postgres de fora, como o Neon) e `CLOUDINARY_URL` (uploads no
Cloudinary), o que permitiria rodar sem disco. Esse caminho **não foi testado**: o PDF/imagem da ficha
e a migração dos dados do SQLite para o Postgres precisariam de conferência antes de valer.
