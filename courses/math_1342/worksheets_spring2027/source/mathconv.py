"""Turn Unicode-typed math in plain text into $LaTeX$ segments that wslib renders
as real Word equations.

    to_tex("SE = √(0.1875 × 0.8125 ÷ 556) = **0.0166**")
    -> "$\\text{SE} = \\sqrt{0.1875 \\times 0.8125 \\div 556} =$ **0.0166**"

A "math span" is a run of math-looking tokens (variables, numbers, operators,
brackets) that contains at least one real math symbol. Prose words, **bold**
markup, blanks (___) and the "  ·  " separator end a span. Numbers on their own
stay plain text.
"""
import re

# Strong tokens: their presence makes a run of tokens an equation.
_STRONG_CHARS = set("̂̄√≈≤≥≠<>=±×÷−+·²³₀₁₂₃ₐᵢμσρχβαΣ∑/^")
_WORDS = {"H0", "Ha", "IQR", "SD", "max", "min", "SE", "df", "ME", "SSG", "SSE", "SST", "MSG", "MSE", "SS", "MS", "F", "R²", "p-value",
          "Residual", "Expected", "observed", "expected", "predicted", "actual", "rows", "columns"}
_TEXT_WORDS = {"IQR", "SD", "SE", "df", "ME", "SSG", "SSE", "SST", "MSG", "MSE", "SS", "MS", "p-value",
               "Residual", "Expected", "observed", "expected", "predicted", "actual", "rows", "columns"}
_BINOPS = {"=", "<", ">", "≈", "≤", "≥", "≠", "±", "×", "÷", "−", "+", "·", "/", ":"}

_TOKEN = re.compile(
    r"\*\*|~~|_{3,}|  ·  |\s{3,}|\s+"         # hard breaks / whitespace
    r"|\\\$"                                    # literal dollar
    r"|P\((?:not\s+)?[A-Z](?:\s+(?:and|or|if|given)\s+[A-Z]|\s*\|\s*[A-Z])?\)"   # P(A), P(A and B), P(A if B)
    r"|p-value|R²|\b[zt]\*(?!\*)|\bQ[13]\b|\bH[0a](?=\s*:)"
    r"|[A-Za-z]{2,}(?:'s)?(?![̂̄_₀₁₂₃ₐᵢ²³])"     # words
    r"|[pnsxμσ][̂̄]?[12](?!\d|[.,]\d)"            # p1, n2, μ1 … (plain-digit subscripts)
    r"|[A-Za-zμσρχβαΣ](?:[̂̄])?(?:_\{[^}]*\}|[₀₁₂₃ₐᵢ])?(?:[²³])?"  # variable with accent/subscript/power
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:°F|%)?|\d+(?:\.\d+)?(?:°F|%)?|\.\d+"      # numbers
    r"|√|[()\[\]{}]|[=<>≈≤≥≠±×÷−+·/:,;.!?'\"]|[²³]|."
)


def _is_word(t):
    return re.fullmatch(r"[A-Za-z]{2,}(?:'s)?", t) is not None


def _mathy(t):
    if t in _WORDS:
        return True
    if _is_word(t):
        return False
    if t in {",", ";", ".", "!", "?", "'", '"', "“", "”", "‘", "’", "a", "I"}:
        return False
    return True


def _strong(t):
    if t.startswith("P(") or t in {"H0", "Ha", "SE", "df", "SSG", "SSE", "MSG", "MSE", "R²", "Q1", "Q3", "IQR"}:
        return True
    if re.fullmatch(r"[zt]\*", t):
        return True
    if re.search(r"_\{|[₀₁₂₃ₐᵢ]", t) or re.fullmatch(r"[pnsxμσ][̂̄]?[12]", t):
        return True
    return any(c in _STRONG_CHARS for c in t)


def _var_tex(t):
    """One variable token -> LaTeX."""
    greek = {"μ": r"\mu", "σ": r"\sigma", "ρ": r"\rho", "χ": r"\chi", "β": r"\beta", "α": r"\alpha", "Σ": r"\sum"}
    t = re.sub(r"^([pnsxμσ][̂̄]?)([12])$", r"\1_{\2}", t)
    m = re.fullmatch(r"([A-Za-zμσρχβαΣ])([̂̄])?(?:_\{([^}]*)\}|([₀₁₂₃ₐᵢ]))?([²³])?(\*)?", t)
    if not m:
        return None
    base, acc, sub1, sub2, pw, star = m.groups()
    out = greek.get(base, base)
    if acc == "̂":
        out = r"\hat{%s}" % out
    elif acc == "̄":
        out = r"\bar{%s}" % out
    sub = sub1 if sub1 is not None else ({"₀": "0", "₁": "1", "₂": "2", "₃": "3", "ₐ": "a", "ᵢ": "i"}.get(sub2) if sub2 else None)
    if sub is not None:
        out += "_{%s}" % sub
    if pw:
        out += "^{%s}" % {"²": "2", "³": "3"}[pw]
    if star:
        out += "^{*}"
    return out


_OPS = {"=": "=", "<": "<", ">": ">", "≈": r"\approx", "≤": r"\le", "≥": r"\ge", "≠": r"\ne", "±": r"\pm",
        "×": r"\times", "÷": r"\div", "−": "-", "+": "+", "·": r"\cdot", "/": "/", ":": ":", "²": "^{2}", "³": "^{3}",
        "(": "(", ")": ")", "[": "[", "]": "]"}


def _span_tex(tokens):
    """Tokens of one math span -> LaTeX (handles √( … ) as \\sqrt{…})."""
    out, i, stack = [], 0, []
    while i < len(tokens):
        t = tokens[i]
        if t.isspace():
            out.append(r" \quad " if len(t) >= 3 else " ")
        elif t == "√":
            # √( … ) or √n
            j = i + 1
            while j < len(tokens) and tokens[j].isspace():
                j += 1
            if j < len(tokens) and tokens[j] == "(":
                out.append(r"\sqrt{")
                stack.append(len(out))
                depth, k = 0, j
                inner = []
                while k < len(tokens):
                    if tokens[k] == "(":
                        depth += 1
                        if depth == 1:
                            k += 1
                            continue
                    elif tokens[k] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    inner.append(tokens[k])
                    k += 1
                out.append(_span_tex(inner).strip())
                out.append("}")
                i = k + 1
                continue
            elif j < len(tokens):
                out.append(r"\sqrt{%s}" % _span_tex([tokens[j]]).strip())
                i = j + 1
                continue
        elif t in _TEXT_WORDS:
            out.append(r"\text{%s} " % t)
        elif t == "R²":
            out.append("R^{2}")
        elif t.startswith("P(") and len(t) > 3:
            inner = t[2:-1]
            inner = re.sub(r"\s*\|\s*", r" \\mid ", inner)
            inner = re.sub(r"\s+(and|or|if|given)\s+", r"\\;\\text{\1}\\; ", inner)
            inner = re.sub(r"^not\s+", r"\\text{not}\; ", inner)
            out.append("P(%s)" % inner)
        elif t.startswith("\x01"):
            out.append(r"\text{%s}" % t[1:])
        elif t in {"H0", "Ha"}:
            out.append("H_{%s}" % t[1])
        elif t in {"Q1", "Q3"}:
            out.append("Q_{%s}" % t[1])
        elif t in {"max", "min"}:
            out.append("\\%s " % t)
        elif t in _OPS:
            op = _OPS[t]
            out.append(op + " " if op.startswith("\\") else op)
        elif re.fullmatch(r"\d[\d,]*(?:\.\d+)?(?:°F|%)?|\.\d+", t):
            t = t.replace(",", "{,}").replace("%", r"\%").replace("°F", r"^{\circ}\text{F}")
            out.append(t)
        else:
            v = _var_tex(t)
            out.append(v if v is not None else t)
        i += 1
    s = "".join(out)
    s = re.sub(r" {2,}", " ", s)
    s = re.sub(r"\s+([)}\]^_,])", r"\1", s)
    return s


def _trim(span):
    """Drop leading/trailing spaces, unbalanced brackets and dangling punctuation from a span."""
    while span and (span[-1].isspace() or span[-1] in {":", "(", "["}):
        span.pop()
    while span and (span[0].isspace() or span[0] in {")", "]", ":", "="}):
        span.pop(0)
    while span and span[-1] == ")" and sum(t == "(" for t in span) < sum(t == ")" for t in span):
        span.pop()
    while span and span[0] == "(" and sum(t == "(" for t in span) > sum(t == ")" for t in span):
        span.pop(0)
    return span


def to_tex(text):
    """Return text with its Unicode math spans rewritten as $LaTeX$."""
    if "$" in text.replace("\\$", ""):
        return text                                   # already converted
    parts = _split_word_formulas(text)
    if len(parts) > 1:
        return "".join(("$" + _wf_tex(s) + "$") if wf else (to_tex(s) if s.strip() else s) for wf, s in parts)
    toks = _TOKEN.findall(text)
    out, cur = [], []

    def flush():
        nonlocal cur
        if not cur:
            return
        # split leading/trailing non-span tokens off
        core = list(cur)
        lead, trail = [], []
        while core and (core[0].isspace() or core[0] in {")", "]", ":", "="}) and not _strong(core[0]):
            lead.append(core.pop(0))
        while core and (core[-1].isspace() or core[-1] in {":", "(", "["}):
            trail.insert(0, core.pop())
        # an unmatched ")" means the span started inside a parenthetical: leave that part as prose
        depth = 0
        for i, tk in enumerate(core):
            depth += (tk == "(") - (tk == ")")
            if depth < 0:
                lead.extend(core[:i + 1])
                core = core[i + 1:]
                break
        # an unmatched "(" means a parenthetical starts inside the span: leave it (and what follows) as prose
        depth, last_open = 0, []
        for i, tk in enumerate(core):
            if tk == "(":
                last_open.append(i)
            elif tk == ")" and last_open:
                last_open.pop()
        if last_open:
            i = last_open[0]
            trail = core[i:] + trail
            core = core[:i]
            while core and core[-1].isspace():
                trail.insert(0, core.pop())
        # balance brackets
        while core and core[-1] == ")" and core.count("(") < core.count(")"):
            trail.insert(0, core.pop())
        while core and core[0] == "(" and core.count("(") > core.count(")"):
            lead.append(core.pop(0))
        # a leading binary operator belongs to the prose before it ("sample size − 1")
        while core and core[0] in _BINOPS and core[0] not in {"−", "±"} or (core and core[0] == "−" and lead and not lead[-1].isspace()):
            lead.append(core.pop(0))
            while core and core[0].isspace():
                lead.append(core.pop(0))
        operands = [t for t in core if not t.isspace() and t not in _BINOPS and t not in "()[]"]
        rich = any(_strong(t) and t not in _BINOPS for t in core) or (
            any(re.fullmatch(r"[A-Za-z]", t) for t in core) and any(t in _BINOPS for t in core))
        if core and (rich or len(operands) >= 2) and any(_strong(t) for t in core) \
                and not all(t in _TEXT_WORDS or t.isspace() for t in core):
            lead_s, trail_s = "".join(lead).replace("\x01", ""), "".join(trail).replace("\x01", "")
            if lead_s.strip() and lead_s != text:
                m = re.match(r"^(.*?)(\)?\s*(?:[=:]\s*)?)$", lead_s, re.S)
                body, tail = m.group(1), m.group(2) or ""
                lead_s = (to_tex(body) if body.strip() and body != text else body) + tail
                if tail and not tail.endswith(" "):
                    lead_s += " "
            if trail_s.strip() and trail_s != text:
                trail_s = to_tex(trail_s)
            out.append(lead_s + "$" + _span_tex(core).strip() + "$" + trail_s)
        else:
            raw = "".join(cur).replace("\x01", "")
            if any(_strong(t) and t not in _BINOPS for t in cur) and re.search(r"[()]", raw) and raw != text:
                # the span was cut by a bracket: convert the pieces between brackets on their own
                raw = "".join(to_tex(piece) if piece.strip() and piece not in "()" else piece
                              for piece in re.split(r"([()])", raw))
            out.append(raw)
        cur = []

    for t in toks:
        if t in {"**", "~~", "  ·  "} or re.fullmatch(r"_{3,}|\s{3,}", t) or t == "\\$":
            flush()
            out.append(t)
        elif t.isspace():
            cur.append(t) if cur else out.append(t)
        elif _mathy(t):
            cur.append(t)
        elif _is_word(t) and [x for x in cur if not x.isspace()][-1:] in (["·"], ["×"]):
            cur.append("\x01" + t)
        else:
            flush()
            out.append(t)
    flush()
    return "".join(out)


# ---- word formulas: "(value − mean) ÷ standard deviation", "count ÷ total" ----
_STOP = {"the", "a", "an", "is", "are", "and", "to", "use", "using", "compute", "gives", "then", "find", "of",
         "with", "for", "from", "by", "be", "it", "if", "when", "where", "so", "or", "in", "at", "on", "as"}
_W = r"[a-z][a-z-]*"
_WRUN = rf"{_W}(?: (?:of |in |beyond |at or beyond )?{_W}){{0,2}}"
_SYM = r"(?:P\([^()]*\)|SE|[zt]\*|[A-Za-zμσ][̂̄]?(?:[₀₁₂]|_\{\w+\})?(?![A-Za-ẑ̄])|\d+(?:\.\d+)?)"
_OPND = rf"(?:\((?:[^()]|\([^()]*\))*\)|{_WRUN}|{_SYM})"
_OPR = r" [÷×±−+] "
_LHS = r"(?:predicted y|P\([^()]*\)|p-value|interval|Expected(?: count)?|z or t|[zt]|p̂|F|Mean)"
_WF = re.compile(rf"(?<![\w(])(?:{_LHS} = )?{_OPND}(?:{_OPR}{_OPND})+")
_WOPS = {"÷": r"\div", "×": r"\times", "±": r"\pm", "−": "-", "+": "+", "=": "="}


def _wf_tex(s):
    """One word formula -> LaTeX, words kept upright as \\text{…}."""
    out = []
    for piece in re.split(r"( [÷×±−+=] |\((?:[^()]|\([^()]*\))*\))", s):
        if not piece:
            continue
        p = piece.strip()
        if p in _WOPS:
            out.append(" %s " % _WOPS[p])
        elif p.startswith("(") and p.endswith(")") and not p.startswith("P("):
            inner = p[1:-1]
            if re.fullmatch(r"[a-z][a-z -]*", inner):
                out.append(r"(\text{%s})" % inner)
            else:
                parts = re.split(r" or ", inner)
                out.append("(" + r" \text{ or } ".join(_wf_tex(x) for x in parts) + ")")
        elif p == "z or t":
            out.append(r"z \text{ or } t")
        elif p == "predicted y":
            out.append(r"\text{predicted } y")
        elif p in {"p-value", "interval", "Expected", "Expected count", "Mean"}:
            out.append(r"\text{%s}" % p)
        elif re.fullmatch(r"[a-z][a-z -]*[a-z]", p) and p != "p-value":
            out.append(r"\text{%s}" % p)
        else:
            out.append(_mixed_tex(p))
    return re.sub(r" {2,}", " ", "".join(out)).strip()


def _sym_tex(p):
    m = re.search(r"\$(.*)\$", to_tex(p + " = 1"))
    return m.group(1).rsplit("=", 1)[0].strip() if m else p


def _mixed_tex(p):
    """'total in A' -> \\text{total in } A"""
    out = []
    for i, part in enumerate(re.split(r"((?<![A-Za-z])[a-z]{2,}(?:[ -][a-z]{2,})*(?![A-Za-z]))", p)):
        if not part.strip():
            out.append(part.replace(" ", r"\ ") if part and out else "")
        elif i % 2:
            out.append(r"\text{%s}" % part)
        else:
            lead, core, trail = re.match(r"(\s*)(.*?)(\s*)$", part).groups()
            out.append((r"\ " if lead else "") + _sym_tex(core) + (r"\ " if trail else ""))
    return "".join(out)


def _word_formula_ok(m, text):
    s = m.group(0)
    words = [w for w in re.findall(r"(?<![\\\w])[a-z]{3,}(?![\ŵ̄])", s)]
    if not words:
        return False                                  # symbols only: the regular converter handles it
    outside = re.sub(r"\((?:[^()]|\([^()]*\))*\)", " ", s)
    if any(w in _STOP - {"of", "in", "at", "or"} for w in re.findall(r"[a-z]+", outside)):
        return False                                  # prose verb/article inside: not a formula
    first = re.match(r"[a-z]+", s)
    if first and first.group(0) in _STOP:
        return False
    if any(op in s for op in ("÷", "×", "±")):
        return True
    # "−" alone: only as a whole cell or a "Label: a − b." definition
    before, after = text[:m.start()].replace("**", "").rstrip(), text[m.end():].replace("**", "").strip()
    return before in ("", ":") or before.endswith(":") and after[:1] in ("", ".", ",")


def _split_word_formulas(text):
    pieces, last = [], 0
    for m in _WF.finditer(text):
        if _word_formula_ok(m, text):
            pieces.append((False, text[last:m.start()]))
            pieces.append((True, m.group(0)))
            last = m.end()
    pieces.append((False, text[last:]))
    return pieces


if __name__ == "__main__":
    import sys
    for line in sys.argv[1:]:
        print(to_tex(line))
