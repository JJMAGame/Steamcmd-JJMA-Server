/*
 * Renderizador Markdown leve do Steamcmd-JJMA-Server.
 * Sem dependências externas. Feito para o conteúdo do bem-vindo.json.
 *
 * Suporta: títulos (# a ######), parágrafos, quebras de linha,
 * negrito (**texto** ou __texto__), itálico (*texto* ou _texto_),
 * riscado (~~texto~~), código inline (`código`), links [texto](url),
 * imagens ![alt](url), listas com marcadores/ordenadas, citações (>),
 * blocos de código (```), linha horizontal (---) e escapes com \.
 *
 * HTML cru digitado no Markdown é mostrado como texto, não interpretado.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.SiteMarkdown = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function isSafeUrl(url) {
    const value = String(url == null ? '' : url).trim();
    if (!value) return false;
    if (/^[a-z][a-z0-9+.-]*:/i.test(value)) {
      return /^(https?:|mailto:)/i.test(value);
    }
    return true;
  }

  function renderInline(source) {
    let text = String(source == null ? '' : source);
    const stash = [];
    const hold = function (html) {
      const token = '\uE000' + stash.length + '\uE001';
      stash.push(html);
      return token;
    };

    // Código inline primeiro, para que o conteúdo dele não seja formatado.
    text = text.replace(/`([^`\n]+)`/g, function (_, code) {
      return hold('<code>' + escapeHtml(code) + '</code>');
    });

    // Imagens.
    text = text.replace(
      /!\[([^\]]*)\]\(\s*<?([^\s)>]+)>?(?:\s+["']([^"']*)["'])?\s*\)/g,
      function (match, alt, url, title) {
        if (!isSafeUrl(url)) return match;
        const titleAttr = title ? ' title="' + escapeHtml(title) + '"' : '';
        return hold(
          '<img src="' + escapeHtml(url) + '" alt="' + escapeHtml(alt) +
          '"' + titleAttr + ' loading="lazy">'
        );
      }
    );

    // Links.
    text = text.replace(
      /\[([^\]]+)\]\(\s*<?([^\s)>]+)>?(?:\s+["']([^"']*)["'])?\s*\)/g,
      function (match, label, url, title) {
        if (!isSafeUrl(url)) return match;
        const attrs = ['href="' + escapeHtml(url) + '"'];
        if (/^https?:\/\//i.test(url)) {
          attrs.push('target="_blank"', 'rel="noopener noreferrer"');
        }
        if (title) attrs.push('title="' + escapeHtml(title) + '"');
        return hold('<a ' + attrs.join(' ') + '>' + renderInline(label) + '</a>');
      }
    );

    // Escapes com barra invertida (ex.: \* vira * literal).
    text = text.replace(/\\([\\`*_{}\[\]()#+\-.!~>])/g, function (_, char) {
      return hold(escapeHtml(char));
    });

    // Escapa HTML no restante do texto.
    text = escapeHtml(text);

    // Ênfase. Negrito antes de itálico.
    text = text.replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_]+?)__/g, '<strong>$1</strong>');
    text = text.replace(/~~([^~]+?)~~/g, '<del>$1</del>');
    text = text.replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g, '$1<em>$2</em>');
    text = text.replace(/(^|[^\w])_([^_\n]+?)_(?!\w)/g, '$1<em>$2</em>');

    text = text.replace(/\uE000(\d+)\uE001/g, function (_, index) {
      return stash[Number(index)] || '';
    });
    return text;
  }

  const UL_RE = /^\s{0,3}[-+*]\s+(.*)$/;
  const OL_RE = /^\s{0,3}(\d+)[.)]\s+(.*)$/;
  const HEADING_RE = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
  const FENCE_RE = /^\s{0,3}```([\w-]*)\s*$/;
  const QUOTE_RE = /^\s{0,3}>\s?(.*)$/;
  const HR_RE = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;
  const BLANK_RE = /^\s*$/;

  function isBlockStart(line) {
    return FENCE_RE.test(line) || HEADING_RE.test(line) || HR_RE.test(line) ||
      QUOTE_RE.test(line) || UL_RE.test(line) || OL_RE.test(line);
  }

  function renderMarkdown(input) {
    const lines = String(input == null ? '' : input).replace(/\r\n?/g, '\n').split('\n');
    const out = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];

      if (BLANK_RE.test(line)) {
        i += 1;
        continue;
      }

      let match = line.match(FENCE_RE);
      if (match) {
        i += 1;
        const code = [];
        while (i < lines.length && !/^\s{0,3}```\s*$/.test(lines[i])) {
          code.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        const cls = match[1] ? ' class="language-' + escapeHtml(match[1]) + '"' : '';
        out.push('<pre><code' + cls + '>' + escapeHtml(code.join('\n')) + '</code></pre>');
        continue;
      }

      match = line.match(HEADING_RE);
      if (match) {
        const level = match[1].length;
        out.push('<h' + level + '>' + renderInline(match[2]) + '</h' + level + '>');
        i += 1;
        continue;
      }

      if (HR_RE.test(line)) {
        out.push('<hr>');
        i += 1;
        continue;
      }

      if (QUOTE_RE.test(line)) {
        const quote = [];
        while (i < lines.length && QUOTE_RE.test(lines[i])) {
          quote.push(lines[i].match(QUOTE_RE)[1]);
          i += 1;
        }
        out.push('<blockquote>' + renderMarkdown(quote.join('\n')) + '</blockquote>');
        continue;
      }

      if (UL_RE.test(line)) {
        const items = [];
        while (i < lines.length) {
          const bullet = lines[i].match(UL_RE);
          if (!bullet) break;
          const parts = [bullet[1]];
          i += 1;
          while (i < lines.length && !BLANK_RE.test(lines[i]) && !isBlockStart(lines[i])) {
            parts.push(lines[i].trim());
            i += 1;
          }
          items.push('<li>' + parts.map(renderInline).join('<br>') + '</li>');
        }
        out.push('<ul>' + items.join('') + '</ul>');
        continue;
      }

      const ordered = line.match(OL_RE);
      if (ordered) {
        const first = Number(ordered[1]);
        const startAttr = first !== 1 ? ' start="' + escapeHtml(String(first)) + '"' : '';
        const items = [];
        while (i < lines.length) {
          const number = lines[i].match(OL_RE);
          if (!number) break;
          const parts = [number[2]];
          i += 1;
          while (i < lines.length && !BLANK_RE.test(lines[i]) && !isBlockStart(lines[i])) {
            parts.push(lines[i].trim());
            i += 1;
          }
          items.push('<li>' + parts.map(renderInline).join('<br>') + '</li>');
        }
        out.push('<ol' + startAttr + '>' + items.join('') + '</ol>');
        continue;
      }

      // Parágrafo: junta linhas até uma linha em branco ou o início de outro bloco.
      const paragraph = [line.trim()];
      i += 1;
      while (i < lines.length && !BLANK_RE.test(lines[i]) && !isBlockStart(lines[i])) {
        paragraph.push(lines[i].trim());
        i += 1;
      }
      out.push('<p>' + paragraph.map(renderInline).join('<br>') + '</p>');
    }

    return out.join('\n');
  }

  return {
    render: renderMarkdown,
    renderInline: renderInline,
    escapeHtml: escapeHtml,
    isSafeUrl: isSafeUrl
  };
});
