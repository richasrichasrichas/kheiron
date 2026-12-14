"""Extratos em CSV, Excel (.xlsx) e PDF, lidos do disco: sem rede e sem biblioteca de fora (o PDF usa o pdftotext).

ler(nome, bytes) -> [(dia, centavos, descricao)], negativo é saída. ValueError traz a frase para a tela.
Cada banco monta o arquivo de um jeito: as colunas são achadas pelo nome, e o app mostra tudo para conferir antes."""
import csv
import io
import re
import shutil
import subprocess
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from xml.etree import ElementTree

FORMATOS = (".csv", ".xlsx", ".pdf")
XML_MAXIMO = 30 * 1024 * 1024
NOMES_DA_DESCRICAO = ("descricao", "title", "estabelecimento", "historico", "lancamento", "detalhe", "memo", "description")
NOMES_DO_VALOR = ("valor", "amount", "quantia", "montante")


def _simples(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto).lower()) if not unicodedata.combining(c)).strip()


def _centavos(valor):
    """'R$ -1.234,56', '1234.56', '(30,00)', '12,00 D' ou um número da planilha -> centavos; None se não for valor."""
    if isinstance(valor, float):
        return round(valor * 100)
    t = re.sub(r"(?i)r\$|\s", "", str(valor)).replace("−", "-")
    negativo = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if t[-1:].upper() in ("D", "C"):
        negativo, t = negativo or t[-1].upper() == "D", t[:-1]
    if t.startswith(("-", "+")) or t.endswith("-"):
        negativo, t = negativo or "-" in (t[:1], t[-1:]), t.strip("+-")
    if "," in t and "." in t:  # o último separador é o dos centavos
        milhar = "." if t.rfind(",") > t.rfind(".") else ","
        t = t.replace(milhar, "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    if not re.fullmatch(r"\d{1,10}(\.\d{1,2})?", t):
        return None
    return round(float(t) * 100) * (-1 if negativo else 1)


def _dia(valor):
    if isinstance(valor, float):  # data de planilha: dias desde 30/12/1899
        return date(1899, 12, 30) + timedelta(days=int(valor)) if 20000 < valor < 80000 else None
    t = str(valor).strip().split(" ")[0].split("T")[0]
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return datetime.strptime(t, formato).date()
        except ValueError:
            pass
    return None


def _colunas(linha):
    """Se a linha é o cabeçalho, {campo: índice}."""
    nomes = [_simples(c) for c in linha]

    def primeira(teste, fora=()):
        return next((i for i, n in enumerate(nomes) if i not in fora and "saldo" not in n and teste(n)), None)

    data = primeira(lambda n: n.startswith(("data", "date", "dt")))
    valor = primeira(lambda n: n.startswith(NOMES_DO_VALOR))
    saida = primeira(lambda n: n.startswith(("debito", "saida")))
    entrada = primeira(lambda n: n.startswith(("credito", "entrada")))
    if data is None or (valor is None and saida is None and entrada is None):
        return None
    descricao = next((i for nome in NOMES_DA_DESCRICAO for i, n in enumerate(nomes) if i != data and n.startswith(nome)), None)
    return {"data": data, "valor": valor, "saida": saida, "entrada": entrada, "descricao": descricao,
            # a fatura do cartão do Nubank escreve a compra como positiva
            "invertido": nomes[:3] == ["date", "title", "amount"]}


def das_linhas(linhas):
    """Tabela (CSV ou planilha) -> movimentos. Pula o que vier antes do cabeçalho e o que não for lançamento."""
    colunas, achados = None, []
    for linha in linhas:
        if colunas is None:
            colunas = _colunas(linha)
            continue

        def celula(chave):
            i = colunas[chave]
            return linha[i] if i is not None and i < len(linha) else ""

        dia = _dia(celula("data"))
        if colunas["valor"] is not None:
            valor = _centavos(celula("valor"))
        else:
            sai, entra = _centavos(celula("saida")), _centavos(celula("entrada"))
            valor = -abs(sai) if sai else abs(entra) if entra else None
        descricao = " ".join(str(celula("descricao")).split())[:120] or "sem descrição"
        if dia and valor and not _simples(descricao).startswith("saldo"):
            achados.append((dia, -valor if colunas["invertido"] else valor, descricao))
    if colunas is None:
        raise ValueError("Não achei as colunas de data e valor nesse arquivo.")
    return achados


def ler_csv(conteudo):
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252", errors="replace")
    cabecalho = next((l for l in texto.splitlines()[:30] if re.search(r"(?i)\bdat[ae]", l) and re.search(r"[;,\t]", l)), "")
    separador = max(";\t,", key=cabecalho.count)
    return das_linhas(csv.reader(io.StringIO(texto), delimiter=separador))


def _planilhas(conteudo):
    """Cada aba do .xlsx como lista de linhas (texto é str, número é float)."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    try:
        zipado = zipfile.ZipFile(io.BytesIO(conteudo))
        if sum(i.file_size for i in zipado.infolist()) > XML_MAXIMO:
            raise ValueError("Planilha grande demais para ser um extrato.")

        def xml(nome):
            bruto = zipado.read(nome)
            if b"<!DOCTYPE" in bruto:
                raise ValueError("Planilha com conteúdo inesperado.")
            return ElementTree.fromstring(bruto)

        comuns = []
        if "xl/sharedStrings.xml" in zipado.namelist():
            comuns = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in xml("xl/sharedStrings.xml").iter(ns + "si")]
        for nome in sorted(n for n in zipado.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
            linhas = []
            for row in xml(nome).iter(ns + "row"):
                linha = []
                for c in row.iter(ns + "c"):
                    letras = re.match(r"[A-Z]*", c.get("r", ""))[0]
                    coluna = -1
                    for letra in letras:
                        coluna = (coluna + 1) * 26 + ord(letra) - ord("A")
                    coluna = coluna if letras else len(linha)
                    if coluna > 200:
                        continue
                    linha += [""] * (coluna + 1 - len(linha))
                    tipo, v = c.get("t"), c.findtext(ns + "v")
                    if tipo == "inlineStr":
                        linha[coluna] = "".join(t.text or "" for t in c.iter(ns + "t"))
                    elif v is not None:
                        linha[coluna] = comuns[int(v)] if tipo == "s" else v if tipo in ("str", "e", "b") else float(v)
                linhas.append(linha)
            yield linhas
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError):
        raise ValueError("Não consegui abrir a planilha. Salve como .xlsx ou CSV.")


def ler_xlsx(conteudo):
    erro = None
    for linhas in _planilhas(conteudo):
        try:
            return das_linhas(linhas)
        except ValueError as e:
            erro = e
    raise erro or ValueError("Planilha vazia.")


_VALOR_NO_TEXTO = re.compile(r"(?<![\d.,])([-−+]\s?)?(?:R\$\s?)?([-−])?(\d{1,3}(?:\.\d{3})*,\d{2})(?![\d.,])(\s?-|\s?[DC]\b)?")
_MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
_DATA_NO_COMECO = re.compile(rf"(?i)^\s*(\d{{1,2}})(?:/(\d{{1,2}})(?:/(\d{{4}}|\d{{2}}))?|\s+({'|'.join(_MESES)})\b\.?(?:\s+(\d{{4}}))?)\s+")


def do_texto(texto, hoje=None):
    """Texto de um PDF -> movimentos: as linhas que começam com data e têm um valor. Saldo e total ficam de fora."""
    hoje = hoje or date.today()
    completas = re.findall(r"\b\d{2}/\d{2}/(\d{4})\b", texto)
    ano_do_papel = int(max(completas)) if completas else hoje.year
    fatura, achados = "fatura" in texto.lower(), []
    for linha in texto.splitlines():
        comeco = _DATA_NO_COMECO.match(linha)
        if not comeco:
            continue
        resto = linha[comeco.end():]
        valores = list(_VALOR_NO_TEXTO.finditer(resto))
        if not valores:
            continue
        d, m, a, mes_escrito, a2 = comeco.groups()
        ano = int(a or a2 or ano_do_papel)
        try:
            dia = date(ano + 2000 if ano < 100 else ano, int(m) if m else _MESES.index(mes_escrito.lower()) + 1, int(d))
            if not (a or a2) and dia > hoje + timedelta(days=45):
                dia = dia.replace(year=dia.year - 1)
        except ValueError:
            continue
        v = valores[0]  # com dois valores na linha, o segundo é o saldo
        descricao = " ".join(resto[:v.start()].split())[:120]
        if not descricao or _simples(descricao).startswith(("saldo", "total")):
            continue
        sinais = f"{v[1] or ''}{v[2] or ''}{(v[4] or '').strip()}".upper()
        centavos = round(float(v[3].replace(".", "").replace(",", ".")) * 100)
        if "-" in sinais or "−" in sinais or "D" in sinais or (fatura and not sinais):
            centavos = -centavos
        if centavos:
            achados.append((dia, centavos, descricao))
    return achados


def ler_pdf(conteudo):
    programa = shutil.which("pdftotext")
    if not programa:
        raise ValueError("Para ler PDF falta o pdftotext (pacote poppler).")
    try:
        saida = subprocess.run([programa, "-layout", "-enc", "UTF-8", "-", "-"], input=conteudo, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise ValueError("O PDF demorou demais para abrir.")
    if saida.returncode:
        if b"password" in saida.stderr.lower():
            raise ValueError("PDF com senha: abra, salve uma cópia sem senha (imprimir em PDF) e importe a cópia.")
        raise ValueError("Não consegui ler o PDF.")
    achados = do_texto(saida.stdout.decode("utf-8", errors="replace"))
    if not achados:
        raise ValueError("Não reconheci lançamentos nesse PDF. Se o banco der OFX, CSV ou Excel, use um deles.")
    return achados


def ler(nome, conteudo):
    extensao = nome.lower().rsplit(".", 1)[-1]
    leitor = {"csv": ler_csv, "xlsx": ler_xlsx, "pdf": ler_pdf}.get(extensao)
    if not leitor:
        raise ValueError("Formato não aceito: use OFX, CSV, Excel (.xlsx) ou PDF.")
    return leitor(conteudo)
