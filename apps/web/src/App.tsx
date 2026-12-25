import {
  ArrowLeftRight,
  Check,
  Copy,
  Eraser,
  Info,
  Keyboard,
  Monitor,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { convertText } from './core/convert';
import type { LatinDirection, Layout, Mode } from './core/maps';

type Theme = 'system' | 'light' | 'dark';
type CopyState = 'idle' | 'copied' | 'error';

const logoUrl = `${import.meta.env.BASE_URL}favicon.svg`;

const EXAMPLES = [
  {
    input: 'qkuo',
    hint: 'AZERTY → hébreu',
    mode: 'hebrew' as const,
    layout: 'azerty' as const,
    latinDir: 'toAz' as const,
  },
  {
    input: 'akuo',
    hint: 'QWERTY → hébreu',
    mode: 'hebrew' as const,
    layout: 'qwerty' as const,
    latinDir: 'toAz' as const,
  },
  {
    input: 'שלום',
    hint: 'hébreu → AZERTY',
    mode: 'hebrew' as const,
    layout: 'azerty' as const,
    latinDir: 'toAz' as const,
  },
  {
    input: 'qwerty',
    hint: 'QWERTY → AZERTY',
    mode: 'latin' as const,
    layout: 'azerty' as const,
    latinDir: 'toAz' as const,
  },
];

function readChoice<T extends string>(
  key: string,
  allowed: readonly T[],
  fallback: T,
): T {
  try {
    const value = localStorage.getItem(key);
    if (value !== null && (allowed as readonly string[]).includes(value)) {
      return value as T;
    }
  } catch {
    // Storage can be unavailable (private mode, embedded webview).
  }
  return fallback;
}

async function writeClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback for browsers/webviews without the Clipboard API.
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

export default function App() {
  const [input, setInput] = useState(() => {
    try {
      return localStorage.getItem('conv-pwa-input') ?? '';
    } catch {
      return '';
    }
  });
  const [mode, setMode] = useState<Mode>(() =>
    readChoice('conv-pwa-mode', ['hebrew', 'latin'] as const, 'hebrew'),
  );
  const [layout, setLayout] = useState<Layout>(() =>
    readChoice('conv-pwa-layout', ['azerty', 'qwerty'] as const, 'azerty'),
  );
  const [latinDir, setLatinDir] = useState<LatinDirection>(() =>
    readChoice('conv-pwa-latin-dir', ['toAz', 'toQw'] as const, 'toAz'),
  );
  const [theme, setTheme] = useState<Theme>(() =>
    readChoice('conv-pwa-theme', ['system', 'light', 'dark'] as const, 'system'),
  );
  const [copyState, setCopyState] = useState<CopyState>('idle');
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const copyTimer = useRef<number | undefined>(undefined);

  const result = useMemo(
    () => convertText(input, { mode, layout, latinDir }),
    [input, mode, layout, latinDir],
  );

  useEffect(() => {
    try {
      localStorage.setItem('conv-pwa-input', input);
    } catch {
      // Persistence is best effort; conversion still works without it.
    }
  }, [input]);

  useEffect(() => {
    try {
      localStorage.setItem('conv-pwa-mode', mode);
      localStorage.setItem('conv-pwa-layout', layout);
      localStorage.setItem('conv-pwa-latin-dir', latinDir);
      localStorage.setItem('conv-pwa-theme', theme);
    } catch {
      // Persistence is best effort.
    }
  }, [mode, layout, latinDir, theme]);

  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => {
      const resolved =
        theme === 'system' ? (media.matches ? 'dark' : 'light') : theme;
      document.documentElement.dataset.theme = resolved;
      document.documentElement.style.colorScheme = resolved;
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) {
        meta.setAttribute(
          'content',
          resolved === 'dark' ? '#080e1a' : '#4f46e5',
        );
      }
    };
    apply();
    if (theme === 'system') {
      media.addEventListener('change', apply);
      return () => media.removeEventListener('change', apply);
    }
    return undefined;
  }, [theme]);

  useEffect(() => {
    return () => {
      if (copyTimer.current !== undefined) {
        window.clearTimeout(copyTimer.current);
      }
    };
  }, []);

  const copy = useCallback(async () => {
    if (!result.output) return;
    const ok = await writeClipboard(result.output);
    setCopyState(ok ? 'copied' : 'error');
    if (copyTimer.current !== undefined) {
      window.clearTimeout(copyTimer.current);
    }
    copyTimer.current = window.setTimeout(() => {
      setCopyState('idle');
    }, 1800);
  }, [result.output]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        event.preventDefault();
        void copy();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [copy]);

  const swap = () => {
    if (!result.output) return;
    if (mode === 'latin') {
      setLatinDir(latinDir === 'toAz' ? 'toQw' : 'toAz');
    }
    setInput(result.output);
    inputRef.current?.focus();
  };

  const clear = () => {
    setInput('');
    setCopyState('idle');
    inputRef.current?.focus();
  };

  const loadExample = (example: (typeof EXAMPLES)[number]) => {
    setMode(example.mode);
    setLayout(example.layout);
    setLatinDir(example.latinDir);
    setInput(example.input);
    inputRef.current?.focus();
  };

  const latinLabel = layout === 'azerty' ? 'Français' : 'Anglais';
  const pair =
    mode === 'hebrew' ? `${latinLabel} ⇄ Hébreu` : 'QWERTY ⇄ AZERTY';
  const subtitle =
    mode === 'hebrew'
      ? 'Collez un texte tapé avec le mauvais clavier, il est converti automatiquement.'
      : "Convertissez un texte QWERTY en AZERTY, ou l'inverse.";

  const status = useMemo(() => {
    if (!input) return 'Collez un texte pour commencer.';
    if (mode === 'latin') {
      return latinDir === 'toAz'
        ? 'Converti QWERTY → AZERTY.'
        : 'Converti AZERTY → QWERTY.';
    }
    if (result.detectedDirection === 'toFr') {
      return `Détecté : hébreu → ${layout.toUpperCase()}.`;
    }
    return `Détecté : latin → hébreu (${layout.toUpperCase()}).`;
  }, [input, mode, latinDir, layout, result.detectedDirection]);

  const copyLabel =
    copyState === 'copied'
      ? 'Copié !'
      : copyState === 'error'
        ? 'Copie impossible'
        : 'Copier';

  const placeholder = 'Collez ou tapez votre texte…';

  const themes = [
    { value: 'system' as const, label: 'Thème automatique', Icon: Monitor },
    { value: 'light' as const, label: 'Thème clair', Icon: Sun },
    { value: 'dark' as const, label: 'Thème sombre', Icon: Moon },
  ];

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand-row">
          <a className="brand" href="./" aria-label="Convertisseur Clavier — accueil">
            <img className="brand-logo" src={logoUrl} alt="" width="52" height="52" />
            <div className="brand-copy">
              <span className="brand-kicker" aria-hidden="true">
                Convertisseur Clavier
              </span>
              <h1>
                <span className="sr-only">Convertisseur Clavier — </span>
                {pair}
              </h1>
            </div>
          </a>
          <div className="header-tools">
            <span className="local-pill">
              <ShieldCheck size={15} aria-hidden="true" />
              100 % local
            </span>
            <div className="theme-switch" role="group" aria-label="Thème">
              {themes.map(({ value, label, Icon }) => (
                <button
                  key={value}
                  type="button"
                  className="icon-button"
                  aria-label={label}
                  aria-pressed={theme === value}
                  title={label}
                  onClick={() => setTheme(value)}
                >
                  <Icon size={15} aria-hidden="true" />
                </button>
              ))}
            </div>
          </div>
        </div>
        <p className="subtitle">{subtitle}</p>
      </header>

      <main>
        <section className="converter-card" aria-label="Convertisseur">
          <div className="card-toolbar">
            <div className="mode-block">
              <span className="control-label">Mode</span>
              <div className="mode-switch" role="group" aria-label="Mode de conversion">
                <button
                  type="button"
                  aria-pressed={mode === 'hebrew'}
                  onClick={() => setMode('hebrew')}
                >
                  Français/Anglais ⇄ Hébreu
                </button>
                <button
                  type="button"
                  aria-pressed={mode === 'latin'}
                  onClick={() => setMode('latin')}
                >
                  QWERTY ⇄ AZERTY
                </button>
              </div>
            </div>
            {mode === 'hebrew' && (
              <label className="layout-block">
                <span className="control-label">Clavier physique</span>
                <span className="select-wrap">
                  <Keyboard size={15} aria-hidden="true" />
                  <select
                    value={layout}
                    onChange={(event) => setLayout(event.target.value as Layout)}
                  >
                    <option value="azerty">AZERTY</option>
                    <option value="qwerty">QWERTY</option>
                  </select>
                </span>
              </label>
            )}
          </div>

          <div className="editor-grid">
            <div className="editor-pane">
              <div className="pane-head">
                <label htmlFor="converter-input">Texte à convertir</label>
                <span className="char-count">
                  {input.length
                    ? `${input.length} caractère${input.length > 1 ? 's' : ''}`
                    : 'Prêt'}
                </span>
              </div>
              <textarea
                ref={inputRef}
                id="converter-input"
                className="text-area"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder={placeholder}
                spellCheck={false}
                dir="auto"
                aria-describedby="conversion-status"
              />
              <div className="pane-foot">
                <span>Collez ou tapez votre texte.</span>
              </div>
            </div>

            <div className="editor-pane output-pane">
              <div className="pane-head">
                <label htmlFor="converter-output">Résultat</label>
                <span className="direction-tag">
                  {result.output
                    ? result.direction === 'rtl'
                      ? 'Hébreu'
                      : 'Latin'
                    : 'En attente'}
                </span>
              </div>
              <textarea
                id="converter-output"
                className="text-area output-area"
                value={result.output}
                readOnly
                dir={result.direction}
                lang={result.direction === 'rtl' ? 'he' : 'fr'}
                placeholder="Le résultat apparaîtra ici."
                spellCheck={false}
                aria-live="polite"
              />
              <div className="pane-foot">
                <span>La conversion reste sur cet appareil.</span>
              </div>
            </div>
          </div>

          <div className="action-bar">
            <p className="status" id="conversion-status" role="status" aria-live="polite">
              <Info size={15} aria-hidden="true" />
              <span>{status}</span>
            </p>
            <div className="button-row">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={swap}
                disabled={!result.output}
              >
                <ArrowLeftRight size={16} aria-hidden="true" />
                Inverser
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={clear}
                disabled={!input}
              >
                <Eraser size={16} aria-hidden="true" />
                Effacer
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void copy()}
                disabled={!result.output}
                aria-keyshortcuts="Control+Enter Meta+Enter"
              >
                {copyState === 'copied' ? (
                  <Check size={16} aria-hidden="true" />
                ) : (
                  <Copy size={16} aria-hidden="true" />
                )}
                {copyLabel}
                <span className="shortcut" aria-hidden="true">
                  <kbd>Ctrl</kbd>+<kbd>Entrée</kbd>
                </span>
              </button>
            </div>
          </div>
        </section>

        <section className="examples" aria-labelledby="examples-title">
          <div className="section-heading">
            <Sparkles size={17} aria-hidden="true" />
            <h2 id="examples-title">Exemples pour tester</h2>
          </div>
          <div className="chips">
            {EXAMPLES.map((example) => (
              <button
                key={`${example.input}-${example.hint}`}
                type="button"
                className="example-chip"
                onClick={() => loadExample(example)}
                aria-label={`Tester ${example.input}, ${example.hint}`}
              >
                <code>{example.input}</code>
                <span>{example.hint}</span>
              </button>
            ))}
          </div>
        </section>
      </main>

      <footer className="foot">
        <span>100 % local · aucune donnée envoyée</span>
        <span className="version">PWA · v{__APP_VERSION__}</span>
      </footer>
    </div>
  );
}
