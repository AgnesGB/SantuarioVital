# Atualizar o Santuário (Edda) no PythonAnywhere

O site continua no PythonAnywhere, de graça. Não precisa configurar variável nenhuma: o projeto
reconhece que está lá, descobre o domínio sozinho e cria a chave secreta num arquivo fora do git
(`medsystem/.chave_secreta`) na primeira vez que sobe.

## A cada atualização

Abra um console **Bash** no PythonAnywhere e rode, um de cada vez:

```
cd ~/SantuarioVital
cp medsystem/db.sqlite3 ~/backup-antes-de-atualizar.sqlite3
git pull --no-rebase origin teorias
cd medsystem
python manage.py migrate
python manage.py importar_sistema --se-vazio
```

Depois, na aba **Web**, clique em **Reload**.

Se o site usa um virtualenv (aparece na aba Web, em "Virtualenv"), ative ele antes dos comandos
`python`: `workon nome-do-virtualenv`.

## Só na primeira vez depois da refatoração

O visual novo precisa de um pacote a mais, o WhiteNoise, que entrega o CSS do site. No console Bash:

```
pip install --user whitenoise
```

(com virtualenv ativo, é `pip install whitenoise`, sem o `--user`). Depois, **Reload** na aba Web.

Sem ele o site abre, mas sem estilo nenhum.

Todo mundo vai precisar entrar de novo uma vez (a chave secreta mudou). As senhas continuam as mesmas.

## Conferir

- Abra o site: o login deve aparecer com o visual novo.
- Entre e abra a sua ficha.
- Se der "Something went wrong", abra o **Error log** na aba Web: a última linha diz o que faltou.

## Opcional

- **HTTPS:** na aba Web, ligue "Force HTTPS".
- **Código de convite** (só cria conta quem souber): no arquivo WSGI (link na aba Web), antes da
  linha que importa o Django, acrescente `os.environ['CODIGO_CONVITE'] = 'o-codigo-que-voce-quiser'`
  e dê Reload.
- **Senha esquecida:** no Início, três pontinhos do membro > "Gerar link de senha nova".

## Se o pull reclamar

- "divergent branches": é o `--no-rebase` do comando acima que resolve.
- Se abrir um editor de texto pedindo mensagem de merge: `Esc`, digite `:wq` e `Enter`.
- Se reclamar de arquivo de imagem em `medsystem/media`, não apague nada: me mande a mensagem.
