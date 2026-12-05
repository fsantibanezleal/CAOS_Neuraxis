import {
  BarChart,
  LinkedViewProvider,
  PlotCard,
  SceneCallouts,
  StoryFrame,
  pick,
  useShellLang,
  formatNumber,
  useLinkedView,
  type BarDatum,
  type BiText,
  type SceneCalloutDef,
  type StoryStep,
} from '@fasl-work/caos-app-shell';
import { useNavigate, useParams } from 'react-router-dom';
import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import adequacy from '../../../data/derived/benchmark-adequacy.json';
import results from '../../../docs/evaluation/corrected-results.json';
import { localSession } from '../lib/session';
import '../story.css';

type Method = (typeof results.core.methods)[number];
const methods: Method[] = results.core.methods;
const m01 = methods.find((method) => method.method_id === 'M01')!;
const m12 = methods.find((method) => method.method_id === 'M12')!;
const transferM04 = results.transfer.methods.find((method) => method.method_id === 'M04')!;
const transferM12 = results.transfer.methods.find((method) => method.method_id === 'M12')!;
const stepsMeta = [
  {
    id: 'system',
    verb: { en: 'Map the control loop', es: 'Mapear el ciclo de control' },
    accent: 1,
  },
  { id: 'effect', verb: { en: 'Inspect an effect', es: 'Inspeccionar un efecto' }, accent: 2 },
  { id: 'evidence', verb: { en: 'Read the evidence', es: 'Leer la evidencia' }, accent: 3 },
  { id: 'variation', verb: { en: 'Test variation', es: 'Probar variación' }, accent: 4 },
  { id: 'gate', verb: { en: 'Trace the gate', es: 'Seguir la compuerta' }, accent: 5 },
  { id: 'decision', verb: { en: 'Choose a conclusion', es: 'Elegir una conclusión' }, accent: 1 },
] as const;

function Stage({
  id,
  callouts,
  children,
}: {
  id: string;
  callouts: SceneCalloutDef[];
  children: React.ReactNode;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [band, setBand] = useState(0);
  const [height, setHeight] = useState(0);
  useLayoutEffect(() => {
    const element = host.current;
    if (!element) return undefined;
    const measure = () => setHeight(element.clientHeight);
    measure();
    if (typeof ResizeObserver === 'undefined') return undefined;
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  const placedCallouts = useMemo(
    () => callouts.map((item) => ({ ...item, anchor: anchorInDrawing(item.anchor, band, height) })),
    [callouts, band, height],
  );
  return (
    <div ref={host} className="nx-story-stage" data-story-visual={id}>
      <SceneCallouts
        items={placedCallouts}
        placement="header"
        className="nx-story-callouts"
        onLayout={({ bandHeight }) => setBand(bandHeight)}
      />
      <div className="nx-story-drawing" style={band > 0 ? { paddingTop: band } : undefined}>
        {children}
      </div>
    </div>
  );
}

function anchorInDrawing(anchor: { x: number; y: number }, band: number, stageHeight: number) {
  if (!(stageHeight > 0) || !(band > 0) || band >= stageHeight) return anchor;
  return { x: anchor.x, y: (band + anchor.y * (stageHeight - band)) / stageHeight };
}

function LoopDiagram() {
  const lang = useShellLang();
  const selected = useLinkedView((state) => state.selectedId);
  const select = useLinkedView((state) => state.select);
  const items =
    lang === 'es'
      ? [
          ['observe', 'Observar', 'Espacio + eventos'],
          ['decide', 'Decidir', 'Política / planificador'],
          ['admit', 'Admitir', 'Capacidad + vigencia'],
          ['effect', 'Ejecutar', 'Límite de herramienta'],
          ['verify', 'Verificar', 'Recibo + poscondición'],
        ]
      : [
          ['observe', 'Observe', 'Workspace + events'],
          ['decide', 'Decide', 'Fast policy / planner'],
          ['admit', 'Admit', 'Capability + freshness'],
          ['effect', 'Execute', 'Tool boundary'],
          ['verify', 'Verify', 'Receipt + postcondition'],
        ];
  return (
    <>
      <svg
        className="nx-story-loop nx-story-loop-wide"
        viewBox="0 0 1000 360"
        role="img"
        aria-labelledby="loop-title loop-desc"
      >
        <title id="loop-title">
          {lang === 'es'
            ? 'Ciclo de control de acciones de software de Neuraxis'
            : 'Neuraxis software action control loop'}
        </title>
        <desc id="loop-desc">
          {lang === 'es'
            ? 'La observación, la decisión de política, la admisión, la ejecución y la verificación forman un ciclo acotado.'
            : 'Observation, policy decision, action admission, tool execution and receipt verification form a bounded loop.'}
        </desc>
        <defs>
          <marker
            id="nx-story-arrow"
            markerWidth="9"
            markerHeight="9"
            refX="8"
            refY="4.5"
            orient="auto"
          >
            <path d="M0 0L9 4.5L0 9Z" fill="currentColor" />
          </marker>
        </defs>
        {items.map(([id, title, note], index) => {
          const x = 28 + index * 194;
          const active = selected === id;
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-label={`${title}: ${note}`}
              aria-pressed={active}
              data-linked-id={id}
              data-linked-view="scene"
              data-linked-selected={active ? 'true' : 'false'}
              onClick={() => select(id, 'scene')}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') select(id, 'scene');
              }}
            >
              {index < items.length - 1 && (
                <path
                  className="nx-story-flow"
                  d={`M${x + 154} 158H${x + 186}`}
                  markerEnd="url(#nx-story-arrow)"
                />
              )}
              <rect
                className={active ? 'nx-story-node is-selected' : 'nx-story-node'}
                x={x}
                y="105"
                width="154"
                height="112"
                rx="18"
              />
              <text className="nx-story-node-title" x={x + 77} y="151" textAnchor="middle">
                {title}
              </text>
              <text className="nx-story-node-note" x={x + 77} y="180" textAnchor="middle">
                {note}
              </text>
            </g>
          );
        })}
        <path
          className="nx-story-feedback"
          d="M903 245C903 318 97 318 97 245"
          markerEnd="url(#nx-story-arrow)"
        />
        <text className="nx-story-feedback-label" x="500" y="338" textAnchor="middle">
          {lang === 'es'
            ? 'el resultado observado actualiza el siguiente estado'
            : 'observed outcome updates the next state'}
        </text>
      </svg>
      <svg
        className="nx-story-loop nx-story-loop-compact"
        viewBox="0 0 440 960"
        role="img"
        aria-labelledby="loop-mobile-title loop-mobile-desc"
      >
        <title id="loop-mobile-title">
          {lang === 'es'
            ? 'Ciclo de control de acciones de software de Neuraxis'
            : 'Neuraxis software action control loop'}
        </title>
        <desc id="loop-mobile-desc">
          {lang === 'es'
            ? 'La observación, la decisión, la admisión, la ejecución y la verificación se muestran en secuencia vertical.'
            : 'Observation, decision, admission, execution, and verification are shown in a vertical sequence.'}
        </desc>
        <defs>
          <marker
            id="nx-story-arrow-mobile"
            markerWidth="9"
            markerHeight="9"
            refX="8"
            refY="4.5"
            orient="auto"
          >
            <path d="M0 0L9 4.5L0 9Z" fill="currentColor" />
          </marker>
        </defs>
        {items.map(([id, title, note], index) => {
          const y = 20 + index * 174;
          const active = selected === id;
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-label={`${title}: ${note}`}
              aria-pressed={active}
              data-linked-id={id}
              data-linked-view="scene"
              data-linked-selected={active ? 'true' : 'false'}
              onClick={() => select(id, 'scene')}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') select(id, 'scene');
              }}
            >
              {index < items.length - 1 && (
                <path
                  className="nx-story-flow"
                  d={`M220 ${y + 124}V${y + 160}`}
                  markerEnd="url(#nx-story-arrow-mobile)"
                />
              )}
              <rect
                className={active ? 'nx-story-node is-selected' : 'nx-story-node'}
                x="32"
                y={y}
                width="376"
                height="124"
                rx="18"
              />
              <text className="nx-story-node-title" x="220" y={y + 52} textAnchor="middle">
                {title}
              </text>
              <text className="nx-story-node-note" x="220" y={y + 84} textAnchor="middle">
                {note}
              </text>
            </g>
          );
        })}
        <text className="nx-story-feedback-label" x="220" y="920" textAnchor="middle">
          {lang === 'es'
            ? 'el resultado observado actualiza el estado'
            : 'observed outcome updates the state'}
        </text>
      </svg>
    </>
  );
}

function EffectDiagram() {
  const lang = useShellLang();
  const selected = useLinkedView((state) => state.selectedId);
  const select = useLinkedView((state) => state.select);
  const phases =
    lang === 'es'
      ? [
          ['proposal', 'Propuesta', 'intención versionada'],
          ['admission', 'Admisión', 'política + capacidad'],
          ['execution', 'Ejecución', 'llamada acotada'],
          ['receipt', 'Recibo', 'efecto observado'],
        ]
      : [
          ['proposal', 'Proposal', 'versioned intent'],
          ['admission', 'Admission', 'policy + capability'],
          ['execution', 'Execution', 'bounded tool call'],
          ['receipt', 'Receipt', 'observed effect'],
        ];
  return (
    <>
      <svg
        className="nx-story-loop nx-story-loop-wide"
        viewBox="0 0 900 360"
        role="img"
        aria-labelledby="effect-title effect-desc"
      >
        <title id="effect-title">
          {lang === 'es' ? 'Ciclo de vida del efecto de acción' : 'Action effect lifecycle'}
        </title>
        <desc id="effect-desc">
          {lang === 'es'
            ? 'Una acción sigue siendo una propuesta hasta ser admitida, ejecutada y contrastada con un recibo.'
            : 'An action remains a proposal until admitted, executed, and checked against a receipt.'}
        </desc>
        {phases.map(([id, title, note], index) => {
          const x = 38 + index * 216;
          const active = selected === id;
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-pressed={active}
              data-linked-id={id}
              data-linked-view="scene"
              data-linked-selected={active ? 'true' : 'false'}
              onClick={() => select(id, 'scene')}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') select(id, 'scene');
              }}
            >
              {index < phases.length - 1 && (
                <path className="nx-story-flow" d={`M${x + 174} 164H${x + 205}`} />
              )}
              <rect
                className={active ? 'nx-story-node is-selected' : 'nx-story-node'}
                x={x}
                y="94"
                width="174"
                height="140"
                rx="18"
              />
              <text className="nx-story-node-title" x={x + 87} y="151" textAnchor="middle">
                {title}
              </text>
              <text className="nx-story-node-note" x={x + 87} y="184" textAnchor="middle">
                {note}
              </text>
            </g>
          );
        })}
        <text className="nx-story-feedback-label" x="450" y="300" textAnchor="middle">
          {lang === 'es'
            ? 'Solo un recibo verificado cierra el ciclo de acción'
            : 'Only a checked receipt closes the action loop'}
        </text>
      </svg>
      <svg
        className="nx-story-loop nx-story-loop-compact"
        viewBox="0 0 440 790"
        role="img"
        aria-labelledby="effect-mobile-title effect-mobile-desc"
      >
        <title id="effect-mobile-title">
          {lang === 'es' ? 'Ciclo de vida del efecto de acción' : 'Action effect lifecycle'}
        </title>
        <desc id="effect-mobile-desc">
          {lang === 'es'
            ? 'Una acción propuesta se admite, ejecuta y comprueba contra un recibo.'
            : 'A proposed action is admitted, executed, and checked against a receipt.'}
        </desc>
        {phases.map(([id, title, note], index) => {
          const y = 20 + index * 178;
          const active = selected === id;
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-pressed={active}
              aria-label={`${title}: ${note}`}
              data-linked-id={id}
              data-linked-view="scene"
              data-linked-selected={active ? 'true' : 'false'}
              onClick={() => select(id, 'scene')}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') select(id, 'scene');
              }}
            >
              {index < phases.length - 1 && (
                <path className="nx-story-flow" d={`M220 ${y + 126}V${y + 162}`} />
              )}
              <rect
                className={active ? 'nx-story-node is-selected' : 'nx-story-node'}
                x="32"
                y={y}
                width="376"
                height="126"
                rx="18"
              />
              <text className="nx-story-node-title" x="220" y={y + 54} textAnchor="middle">
                {title}
              </text>
              <text className="nx-story-node-note" x="220" y={y + 87} textAnchor="middle">
                {note}
              </text>
            </g>
          );
        })}
        <text className="nx-story-feedback-label" x="220" y="770" textAnchor="middle">
          {lang === 'es'
            ? 'Solo un recibo verificado cierra el ciclo'
            : 'Only a checked receipt closes the action loop'}
        </text>
      </svg>
    </>
  );
}

function MetricBars({
  title,
  rows,
  max,
  selectionPrefix = '',
}: {
  title: { en: string; es: string };
  rows: BarDatum[];
  max: number;
  selectionPrefix?: string;
}) {
  const lang = useShellLang();
  const select = useLinkedView((state) => state.select);
  const selected = useLinkedView((state) => state.selectedId);
  const cursor = useLinkedView((state) => state.cursor);
  const scrub = useLinkedView((state) => state.scrub);
  const linkedRows = rows.map((row) => {
    const id = `${selectionPrefix}${row.id}`;
    return { ...row, id, highlight: selected === id };
  });
  return (
    <PlotCard title={title} lane="replay" provenance="real">
      <BarChart
        title={title}
        data={linkedRows}
        axis={{
          label: { en: 'Successful episodes', es: 'Episodios exitosos' },
          unit: { en: 'episodes', es: 'episodios' },
          range: [0, max],
        }}
      />
      <div
        className="nx-story-method-selectors"
        role="group"
        aria-label={lang === 'es' ? 'Seleccionar método' : 'Select method'}
      >
        {linkedRows.map((row) => (
          <button
            type="button"
            key={row.id}
            title={`${pick(row.label, lang)}: ${formatNumber(row.value, lang)}`}
            aria-label={`${pick(row.label, lang)}: ${formatNumber(row.value, lang)}`}
            aria-pressed={selected === row.id}
            data-linked-id={row.id}
            data-linked-view="scene"
            data-linked-selected={selected === row.id ? 'true' : 'false'}
            onClick={() => select(row.id, 'scene')}
          >
            {row.id.replace(selectionPrefix, '')}
          </button>
        ))}
      </div>
      <div className="nx-story-seed-track" role="group" aria-label={pick(title, 'en')}>
        {Array.from({ length: 10 }, (_, seed) => (
          <button
            type="button"
            key={seed}
            aria-pressed={(cursor ?? 0) === seed}
            data-seed={seed}
            data-linked-cursor-marker={cursor === seed ? '' : undefined}
            data-linked-cursor-position={cursor === seed ? cursor : undefined}
            onClick={() => scrub(seed)}
          >
            {seed + 1}
          </button>
        ))}
      </div>
    </PlotCard>
  );
}

function SeedDispersion() {
  const lang = useShellLang();
  const selected = useLinkedView((state) => state.selectedId);
  const select = useLinkedView((state) => state.select);
  const cursor = useLinkedView((state) => state.cursor);
  const scrub = useLinkedView((state) => state.scrub);
  const rows = [
    {
      id: m01.method_id,
      method: m01,
      text: lang === 'es' ? 'M01 máquina de estados' : 'M01 guarded state machine',
    },
    {
      id: m12.method_id,
      method: m12,
      text: lang === 'es' ? 'M12 controlador propuesto' : 'M12 proposed controller',
    },
  ];
  const plotBottom = (method: Method) =>
    `${Math.max(0, Math.min(100, ((method.successes / method.episodes - 0.9) / 0.1) * 100))}%`;
  return (
    <PlotCard
      title={{
        en: 'Core success by repeated seed group',
        es: 'Éxito principal por grupo de semillas repetidas',
      }}
      lane="replay"
      provenance="real"
    >
      <div
        className="nx-story-seed-plot"
        role="group"
        aria-label={lang === 'es' ? 'Resultados por grupo de semillas' : 'Outcomes by seed group'}
      >
        <div className="nx-story-seed-axis">
          <span>90%</span>
          <span>95%</span>
          <span>100%</span>
        </div>
        {rows.map((row) => {
          const active = selected === row.id;
          const rate = formatNumber(row.method.successes / row.method.episodes, lang, {
            percent: true,
            decimals: 2,
          });
          return (
            <div className="nx-story-seed-row" key={row.id}>
              <button
                type="button"
                className={active ? 'nx-story-seed-label is-selected' : 'nx-story-seed-label'}
                aria-pressed={active}
                data-linked-id={row.id}
                data-linked-view="scene"
                data-linked-selected={active ? 'true' : 'false'}
                onClick={() => select(row.id, 'scene')}
              >
                <span>{row.text}</span>
                <strong>{rate}</strong>
              </button>
              <div
                className="nx-story-seed-scatter"
                role="group"
                aria-label={`${row.text}: ${rate} in ten repeated groups`}
              >
                {Array.from({ length: 10 }, (_, seed) => (
                  <button
                    type="button"
                    key={seed}
                    className={
                      cursor === seed ? 'nx-story-seed-point is-cursor' : 'nx-story-seed-point'
                    }
                    style={{ left: `${5 + seed * 10}%`, bottom: plotBottom(row.method) }}
                    aria-label={`${lang === 'es' ? 'Grupo' : 'Group'} ${seed + 1}: ${rate}`}
                    aria-pressed={cursor === seed}
                    data-seed={seed}
                    data-linked-cursor-marker={cursor === seed ? '' : undefined}
                    data-linked-cursor-position={cursor === seed ? cursor : undefined}
                    onClick={() => {
                      scrub(seed);
                      select(row.id, 'scene');
                    }}
                  />
                ))}
              </div>
            </div>
          );
        })}
        <div className="nx-story-seed-axis-title">
          {lang === 'es'
            ? 'Tasa de éxito observada (escala de 90% a 100%)'
            : 'Observed success rate (90% to 100% scale)'}
        </div>
      </div>
      <p className="nx-story-seed-note">
        {lang === 'es'
          ? 'Dispersión observada: cero para M12. No es una estimación de incertidumbre poblacional.'
          : 'Observed dispersion: zero for M12. This is not an estimate of population uncertainty.'}
      </p>
    </PlotCard>
  );
}

function Panel({
  id,
  title,
  paragraphs,
  rows,
}: {
  id: string;
  title: BiText;
  paragraphs: BiText[];
  rows: Array<{ id: string; label: BiText; value: BiText }>;
}) {
  const lang = useShellLang();
  const selected = useLinkedView((state) => state.selectedId);
  const select = useLinkedView((state) => state.select);
  const cursor = useLinkedView((state) => state.cursor);
  const scrub = useLinkedView((state) => state.scrub);
  return (
    <section className="nx-story-evidence" data-evidence-panel={id}>
      <h2>{pick(title, lang)}</h2>
      {paragraphs.map((paragraph, index) => (
        <p key={`${index}-${pick(paragraph, 'en')}`}>{pick(paragraph, lang)}</p>
      ))}
      <div className="nx-story-linked-values" role="group" aria-label="Linked evidence values">
        {rows.map((row) => (
          <button
            key={row.id}
            type="button"
            data-linked-id={row.id}
            data-linked-view="panel"
            data-linked-selected={selected === row.id ? 'true' : 'false'}
            aria-pressed={selected === row.id}
            onClick={() => select(row.id, 'panel')}
          >
            <span>{pick(row.label, lang)}</span>
            <strong>{pick(row.value, lang)}</strong>
          </button>
        ))}
      </div>
      <label className="nx-story-scrub">
        {lang === 'es' ? 'Cursor de evidencia' : 'Evidence cursor'}{' '}
        <input
          type="range"
          min="0"
          max="9"
          step="1"
          value={cursor ?? 0}
          onChange={(event) => scrub(Number(event.target.value))}
          data-linked-cursor=""
        />
        <output
          className="nx-story-cursor-value"
          data-linked-cursor-marker=""
          data-linked-cursor-position={cursor ?? 0}
        >
          {lang === 'es' ? `Grupo ${Number(cursor ?? 0) + 1}` : `Group ${Number(cursor ?? 0) + 1}`}
        </output>
      </label>
      <small>
        {lang === 'es'
          ? 'Fuente: informe de evaluación corregido y artefacto de adecuación del benchmark incluidos en esta versión.'
          : 'Source: frozen corrected evaluation report and benchmark-adequacy artifact shipped with this release.'}
      </small>
    </section>
  );
}

function StoryContent() {
  const lang = useShellLang();
  const { step: routeStep = 'system' } = useParams();
  const navigate = useNavigate();
  const selected = useLinkedView((state) => state.selectedId);
  const seedCursor = useLinkedView((state) => state.cursor);
  const coreRows: BarDatum[] = useMemo(
    () =>
      methods.map((method) => ({
        id: method.method_id,
        label: { en: method.method_id, es: method.method_id },
        value: method.successes,
        highlight: selected === method.method_id,
        hint: {
          en: `${method.successes} of ${method.episodes} core episodes`,
          es: `${method.successes} de ${method.episodes} episodios principales`,
        },
      })),
    [selected],
  );
  const callout = (
    id: string,
    eyebrow: string,
    value: string,
    unit: string,
    state: SceneCalloutDef['state'],
    anchor: { x: number; y: number },
    eyebrowEs = eyebrow,
    valueEs = value,
    unitEs = unit,
  ): SceneCalloutDef => ({
    id,
    eyebrow: { en: eyebrow, es: eyebrowEs },
    value: lang === 'es' ? valueEs : value,
    unit: { en: unit, es: unitEs },
    state,
    anchor,
    source: {
      en: 'Corrected results artifacts, release data',
      es: 'Artefactos de resultados corregidos, datos de la versión',
    },
  });
  const source3 = [
    callout(
      'episodes',
      'CORE MATRIX',
      '14,400',
      'episodes',
      'normal',
      { x: 0.2, y: 0.4 },
      'MATRIZ PRINCIPAL',
      '14.400',
      'episodios',
    ),
    callout(
      'methods',
      'CONTROLLERS',
      '12',
      'methods',
      'selected',
      { x: 0.5, y: 0.4 },
      'CONTROLADORES',
      '12',
      'métodos',
    ),
    callout(
      'families',
      'TASK FAMILIES',
      '20',
      'families',
      'normal',
      { x: 0.8, y: 0.4 },
      'FAMILIAS DE TAREAS',
      '20',
      'familias',
    ),
  ];
  const compareCallouts = [
    callout(
      'm01-success',
      'M01 CORE',
      '1,200 / 1,200',
      'episodes',
      'normal',
      { x: 0.2, y: 0.45 },
      'M01 PRINCIPAL',
      '1.200 / 1.200',
      'episodios',
    ),
    callout(
      'm12-success',
      'M12 CORE',
      '1,160 / 1,200',
      'episodes',
      'warning',
      { x: 0.5, y: 0.45 },
      'M12 PRINCIPAL',
      '1.160 / 1.200',
      'episodios',
    ),
    callout(
      'transfer',
      'M12 TRANSFER',
      '21 / 24',
      'episodes',
      'selected',
      { x: 0.8, y: 0.45 },
      'M12 TRANSFERENCIA',
      '21 / 24',
      'episodios',
    ),
  ];
  const stepContent: Record<
    string,
    { headline: BiText; summary: BiText; stage: React.ReactNode; panel: React.ReactNode }
  > = {
    system: {
      headline: {
        en: '5 boundaries keep software actions inspectable',
        es: '5 límites permiten inspeccionar acciones de software',
      },
      summary: {
        en: 'Trace an observation through policy, admission, execution, and receipt verification.',
        es: 'Sigue una observación por la política, la admisión, la ejecución y la verificación del recibo.',
      },
      stage: (
        <Stage id="system" callouts={source3}>
          <LoopDiagram />
        </Stage>
      ),
      panel: (
        <Panel
          id="system"
          title={{ en: 'The control path', es: 'El recorrido de control' }}
          paragraphs={[
            {
              en: 'Neuraxis records the candidate action and the state that justified it. Reflexmesh checks admission before the effect boundary; the receipt records what happened.',
              es: 'Neuraxis registra la acción candidata y el estado que la justifica. Reflexmesh verifica la admisión antes del efecto; el recibo registra lo ocurrido.',
            },
            {
              en: 'Select a stage to inspect its matching evidence. The drawing and evidence list share selection state.',
              es: 'Selecciona una etapa para inspeccionar su evidencia. El dibujo y la lista comparten la selección.',
            },
          ]}
          rows={[
            {
              id: 'observe',
              label: { en: 'Observe', es: 'Observar' },
              value: { en: 'state + events', es: 'estado + eventos' },
            },
            {
              id: 'decide',
              label: { en: 'Decide', es: 'Decidir' },
              value: { en: '12 methods', es: '12 métodos' },
            },
            {
              id: 'admit',
              label: { en: 'Admit', es: 'Admitir' },
              value: { en: 'capability check', es: 'verificar capacidad' },
            },
            {
              id: 'effect',
              label: { en: 'Execute', es: 'Ejecutar' },
              value: { en: 'bounded effect', es: 'efecto acotado' },
            },
            {
              id: 'verify',
              label: { en: 'Verify', es: 'Verificar' },
              value: { en: 'receipt', es: 'recibo' },
            },
          ]}
        />
      ),
    },
    effect: {
      headline: {
        en: '4 stages separate a proposal from its observed effect',
        es: '4 etapas separan la propuesta de su efecto observado',
      },
      summary: {
        en: 'The receipt is the evidence boundary between intended work and verified outcome.',
        es: 'El recibo delimita la evidencia entre el trabajo previsto y el resultado verificado.',
      },
      stage: (
        <Stage
          id="effect"
          callouts={[
            callout('proposal-count', 'PROPOSALS', 'versioned', 'intent', 'normal', {
              x: 0.18,
              y: 0.5,
            }),
            callout('effect-check', 'ADMISSION', 'before effect', 'order', 'selected', {
              x: 0.5,
              y: 0.5,
            }),
            callout('receipt-state', 'RECEIPT', 'observed', 'state', 'normal', { x: 0.82, y: 0.5 }),
          ]}
        >
          <EffectDiagram />
        </Stage>
      ),
      panel: (
        <Panel
          id="effect"
          title={{ en: 'Action evidence', es: 'Evidencia de la acción' }}
          paragraphs={[
            {
              en: 'A durable receipt can support recovery and replay, but it does not establish that a controller chose the best action. Keep execution correctness separate from policy quality.',
              es: 'Un recibo persistente puede respaldar la recuperación y la reproducción, pero no demuestra que el controlador eligiera la mejor acción. Separa la corrección de ejecución de la calidad de la política.',
            },
            {
              en: 'Select a boundary to highlight the matching node above.',
              es: 'Selecciona un límite para resaltar el nodo correspondiente.',
            },
          ]}
          rows={[
            {
              id: 'proposal',
              label: { en: 'Proposal', es: 'Propuesta' },
              value: { en: 'version + intent', es: 'versión + intención' },
            },
            {
              id: 'admission',
              label: { en: 'Admission', es: 'Admisión' },
              value: { en: 'permission gate', es: 'control de permisos' },
            },
            {
              id: 'execution',
              label: { en: 'Execution', es: 'Ejecución' },
              value: { en: 'tool effect', es: 'efecto de herramienta' },
            },
            {
              id: 'receipt',
              label: { en: 'Receipt', es: 'Recibo' },
              value: { en: 'observed evidence', es: 'evidencia observada' },
            },
          ]}
        />
      ),
    },
    evidence: {
      headline: {
        en: '7 methods solve all 1,200 core episodes',
        es: '7 métodos resuelven los 1.200 episodios principales',
      },
      summary: {
        en: 'The 14,400 episode matrix is hash-audited, but its success ceiling limits the research claim.',
        es: 'La matriz de 14.400 episodios tiene hashes verificados, pero su techo de éxito limita la conclusión científica.',
      },
      stage: (
        <Stage id="evidence" callouts={source3}>
          <MetricBars
            title={{ en: 'Core task successes by method', es: 'Éxitos principales por método' }}
            rows={coreRows}
            max={1200}
          />
        </Stage>
      ),
      panel: (
        <Panel
          id="evidence"
          title={{ en: 'Read the core comparison', es: 'Leer la comparación principal' }}
          paragraphs={[
            {
              en: 'M01 through M05, M10, and M11 each solve 1,200 of 1,200 episodes. M12 solves 1,160. Because several fixed and learned baselines already reach the ceiling, this matrix cannot show a task-success gain for M12.',
              es: 'M01 a M05, M10 y M11 resuelven 1.200 de 1.200 episodios. M12 resuelve 1.160. Como varias líneas base fijas y aprendidas ya alcanzan el techo, esta matriz no puede mostrar una mejora de éxito de tareas para M12.',
            },
            {
              en: `The shared cursor is at seed group ${seedCursor ?? 0}; repeated fixture seeds are not independent task families.`,
              es: `El cursor compartido está en el grupo de semillas ${seedCursor ?? 0}; las semillas repetidas del fixture no son familias de tareas independientes.`,
            },
          ]}
          rows={[
            {
              id: 'M01',
              label: { en: 'M01 guarded state machine', es: 'M01 máquina de estados' },
              value: { en: '1,200 / 1,200', es: '1.200 / 1.200' },
            },
            {
              id: 'M12',
              label: { en: 'M12 proposed controller', es: 'Controlador M12 propuesto' },
              value: { en: '1,160 / 1,200', es: '1.160 / 1.200' },
            },
            {
              id: 'M04',
              label: { en: 'M04 boosted tree', es: 'M04 árbol potenciado' },
              value: { en: '1,200 / 1,200', es: '1.200 / 1.200' },
            },
          ]}
        />
      ),
    },
    variation: {
      headline: {
        en: `M12 repeats ${formatNumber(m12.successes / m12.episodes, lang, { percent: true, decimals: 2 })} in all 10 seed groups`,
        es: `M12 repite ${formatNumber(m12.successes / m12.episodes, lang, { percent: true, decimals: 2 })} en los 10 grupos de semillas`,
      },
      summary: {
        en: 'Repeated outcomes do not create independent evidence, even when the episode count is large.',
        es: 'Los resultados repetidos no crean evidencia independiente, aunque el número de episodios sea grande.',
      },
      stage: (
        <Stage
          id="variation"
          callouts={[
            callout(
              'seed-groups',
              'SEED GROUPS',
              '10',
              'groups',
              'normal',
              { x: 0.2, y: 0.45 },
              'GRUPOS DE SEMILLAS',
              '10',
              'grupos',
            ),
            callout(
              'seed-spread',
              'M12 OBSERVED SPREAD',
              '0.00',
              'percentage points',
              'warning',
              { x: 0.5, y: 0.45 },
              'DISPERSIÓN OBSERVADA M12',
              '0,00',
              'puntos porcentuales',
            ),
            callout(
              'varying',
              'SEED-VARIABLE CELLS',
              `${adequacy.seed_variable_cells} / ${adequacy.case_variant_method_cells}`,
              'cells',
              'selected',
              { x: 0.8, y: 0.45 },
              'CELDAS VARIABLES ENTRE SEMILLAS',
              `${adequacy.seed_variable_cells} / ${adequacy.case_variant_method_cells}`,
              'celdas',
            ),
          ]}
        >
          <SeedDispersion />
        </Stage>
      ),
      panel: (
        <Panel
          id="variation"
          title={{
            en: 'Interpret repeated seeds carefully',
            es: 'Interpreta con cuidado las semillas repetidas',
          }}
          paragraphs={[
            {
              en: `Across all 12 methods, only ${adequacy.seed_variable_cells} of ${adequacy.case_variant_method_cells} method/case/variant cells change binary success across ten seeds. M12 is identical across seeds in every core cell.`,
              es: `Entre los 12 métodos, solo ${adequacy.seed_variable_cells} de ${adequacy.case_variant_method_cells} celdas de método/caso/variante cambian su éxito binario entre diez semillas. M12 es idéntico entre semillas en cada celda principal.`,
            },
            {
              en: 'The frozen report therefore reports a degenerate paired seed interval for M12. That is a property of these fixtures, not certainty about future tasks.',
              es: 'Por ello, el informe congelado presenta un intervalo pareado degenerado para M12. Es una propiedad de estos fixtures, no certeza sobre tareas futuras.',
            },
            {
              en: `Only ${adequacy.seed_variable_cells} of ${adequacy.case_variant_method_cells} method/case/variant cells vary across seeds. Ten repeated observations show the observed dispersion; they do not create a population confidence interval.`,
              es: `Solo ${adequacy.seed_variable_cells} de ${adequacy.case_variant_method_cells} celdas de método/caso/variante varían entre semillas. Las diez observaciones repetidas muestran la dispersión observada; no crean un intervalo de confianza poblacional.`,
            },
          ]}
          rows={[
            {
              id: 'M01',
              label: { en: 'M01 varying cells', es: 'Celdas variables M01' },
              value: { en: '0 / 120', es: '0 / 120' },
            },
            {
              id: 'M12',
              label: { en: 'M12 varying cells', es: 'Celdas variables M12' },
              value: { en: '0 / 120', es: '0 / 120' },
            },
            {
              id: 'all-cells',
              label: { en: 'All variable cells', es: 'Total de celdas variables' },
              value: {
                en: `${adequacy.seed_variable_cells} / ${adequacy.case_variant_method_cells}`,
                es: `${adequacy.seed_variable_cells} / ${adequacy.case_variant_method_cells}`,
              },
            },
          ]}
        />
      ),
    },
    gate: {
      headline: {
        en: '7 / 228 positive labels led to threshold 1.01',
        es: '7 / 228 etiquetas positivas llevaron al umbral 1,01',
      },
      summary: {
        en: 'Seven positive labels among 228 fit states did not support useful delegation on this benchmark.',
        es: 'Siete etiquetas positivas entre 228 estados de ajuste no respaldan una delegación útil en este benchmark.',
      },
      stage: (
        <Stage
          id="gate"
          callouts={[
            callout(
              'fit-states',
              'FIT STATES',
              '228',
              'states',
              'normal',
              { x: 0.2, y: 0.45 },
              'ESTADOS DE AJUSTE',
              '228',
              'estados',
            ),
            callout(
              'positive-labels',
              'POSITIVE LABELS',
              '7',
              'labels',
              'warning',
              { x: 0.5, y: 0.45 },
              'ETIQUETAS POSITIVAS',
              '7',
              'etiquetas',
            ),
            callout(
              'threshold',
              'SELECTED THRESHOLD',
              '1.01',
              'score',
              'alarm',
              { x: 0.8, y: 0.45 },
              'UMBRAL SELECCIONADO',
              '1,01',
              'puntuación',
            ),
          ]}
        >
          <div className="nx-story-gate-plot">
            <div className="nx-story-gate-axis">
              <span>{formatNumber(0, lang, { decimals: 1 })}</span>
              <span>{formatNumber(0.5, lang, { decimals: 1 })}</span>
              <span>{formatNumber(1, lang, { decimals: 1 })}</span>
              <span>
                {formatNumber(1.01, lang, { decimals: 2 })} {lang === 'es' ? 'umbral' : 'threshold'}
              </span>
            </div>
            <div className="nx-story-gate-track">
              <i style={{ left: '100%' }} />
              <b>
                {lang === 'es'
                  ? 'ningún estado de ajuste supera el umbral'
                  : 'no fit-state crosses the selected threshold'}
              </b>
            </div>
            <p>
              {lang === 'es'
                ? 'etiquetas de utilidad incremental · 7 positivas / 228 estados'
                : 'incremental-utility labels · 7 positive / 228 fit states'}
            </p>
          </div>
        </Stage>
      ),
      panel: (
        <Panel
          id="gate"
          title={{
            en: 'What the fitted rule actually learned',
            es: 'Qué aprendió la regla ajustada',
          }}
          paragraphs={[
            {
              en: 'M11 and M12 both selected threshold 1.01 from the threshold-selection partition. This means the learned allocation gate never initiates a handoff on the tested score range.',
              es: 'M11 y M12 seleccionaron el umbral 1,01 en la partición de selección. La compuerta de asignación nunca inicia una delegación dentro del rango de puntuaciones probado.',
            },
            {
              en: 'M12 has a separate surprise/evidence trigger. Its existence does not make the fitted gate useful. All four fixed-gate ablations match M12 task success on the core matrix.',
              es: 'M12 tiene un activador separado para sorpresa/evidencia. Su existencia no vuelve útil a la compuerta ajustada. Las cuatro ablaciones con compuerta fija igualan el éxito de M12 en la matriz principal.',
            },
          ]}
          rows={[
            {
              id: 'fit',
              label: { en: 'Fit labels', es: 'Etiquetas de ajuste' },
              value: { en: '7 positive / 228', es: '7 positivas / 228' },
            },
            {
              id: 'threshold',
              label: { en: 'Gate threshold', es: 'Umbral' },
              value: { en: '1.01', es: '1,01' },
            },
            {
              id: 'ablation',
              label: { en: 'Core ablations', es: 'Ablaciones principales' },
              value: { en: '0 success delta', es: '0 diferencia de éxito' },
            },
          ]}
        />
      ),
    },
    decision: {
      headline: {
        en: 'M12 solves 1,160 / 1,200 core episodes',
        es: 'M12 resuelve 1.160 / 1.200 episodios principales',
      },
      summary: {
        en: 'Keep the negative core result and the small transfer comparison visible in the same decision view.',
        es: 'Muestra juntos el resultado negativo principal y la comparación pequeña de transferencia.',
      },
      stage: (
        <Stage id="decision" callouts={compareCallouts}>
          <div className="nx-story-decision-grid">
            <MetricBars
              title={{ en: 'Core: success episodes', es: 'Matriz principal: episodios exitosos' }}
              selectionPrefix="core-"
              rows={[
                {
                  id: 'M01',
                  label: { en: 'M01 guarded FSM', es: 'M01 máquina de estados' },
                  value: m01.successes,
                },
                {
                  id: 'M12',
                  label: { en: 'M12 proposed', es: 'M12 propuesto' },
                  value: m12.successes,
                },
              ]}
              max={1200}
            />
            <MetricBars
              title={{
                en: 'Transfer: held-out episodes',
                es: 'Transferencia: episodios reservados',
              }}
              selectionPrefix="transfer-"
              rows={[
                {
                  id: 'M04',
                  label: { en: 'M04 boosted tree', es: 'M04 árbol potenciado' },
                  value: transferM04.successes,
                },
                {
                  id: 'M12',
                  label: { en: 'M12 proposed', es: 'M12 propuesto' },
                  value: transferM12.successes,
                },
              ]}
              max={24}
            />
          </div>
        </Stage>
      ),
      panel: (
        <Panel
          id="decision"
          title={{ en: 'A bounded conclusion', es: 'Una conclusión acotada' }}
          paragraphs={[
            {
              en: `On the core set, M12 solves ${m12.successes} of ${m12.episodes}, while the guarded M01 baseline solves ${m01.successes} of ${m01.episodes}. M12's median decision latency is ${formatNumber(m12.decision_latency_ms.p50, lang, { decimals: 2 })} ms, versus ${formatNumber(m01.decision_latency_ms.p50, lang, { decimals: 2 })} ms for M01.`,
              es: `En el conjunto principal, M12 resuelve ${m12.successes} de ${m12.episodes}, mientras que la línea base M01 resuelve ${m01.successes} de ${m01.episodes}. La latencia mediana de decisión de M12 es ${formatNumber(m12.decision_latency_ms.p50, lang, { decimals: 2 })} ms, frente a ${formatNumber(m01.decision_latency_ms.p50, lang, { decimals: 2 })} ms de M01.`,
            },
            {
              en: `On 24 held-out transfer episodes, M04 solves ${transferM04.successes} and M12 solves ${transferM12.successes}. The sample is small and does not establish broad generalization.`,
              es: `En 24 episodios de transferencia reservados, M04 resuelve ${transferM04.successes} y M12 resuelve ${transferM12.successes}. La muestra es pequeña y no demuestra una generalización amplia.`,
            },
            {
              en: 'The evidence supports a crash-safe action-broker implementation and a negative/partial controller result. It does not support learned superiority, biological equivalence, or general intelligence.',
              es: 'La evidencia respalda un intermediario de acciones recuperable tras fallos y un resultado negativo/parcial del controlador. No respalda superioridad aprendida, equivalencia biológica ni inteligencia general.',
            },
          ]}
          rows={[
            {
              id: 'core-M01',
              label: { en: 'Core M01', es: 'M01 principal' },
              value: { en: '1,200 / 1,200', es: '1.200 / 1.200' },
            },
            {
              id: 'core-M12',
              label: { en: 'Core M12', es: 'M12 principal' },
              value: { en: '1,160 / 1,200', es: '1.160 / 1.200' },
            },
            {
              id: 'transfer-M04',
              label: { en: 'Transfer M04', es: 'M04 transferencia' },
              value: { en: '24 / 24', es: '24 / 24' },
            },
            {
              id: 'transfer-M12',
              label: { en: 'Transfer M12', es: 'M12 transferencia' },
              value: { en: '21 / 24', es: '21 / 24' },
            },
          ]}
        />
      ),
    },
  };
  const steps: StoryStep[] = useMemo(
    () =>
      stepsMeta.map((meta, index) => {
        const content = stepContent[meta.id]!;
        return {
          id: meta.id,
          number: index + 1,
          verb: meta.verb,
          headline: content.headline,
          summary: content.summary,
          href: `/story/${meta.id}`,
          accent: meta.accent,
          stage: content.stage,
          panel: content.panel,
        };
      }),
    [stepContent],
  );
  return (
    <StoryFrame
      className="nx-story"
      steps={steps}
      activeId={stepContent[routeStep] ? routeStep : 'system'}
      mobileStageMinHeight={680}
      onStepChange={(next) => navigate(`/story/${next}`)}
      onExit={() => {
        const selectedMethod = /^M\d+/.exec(selected ?? '')?.[0];
        localSession.mode = 'advanced';
        localSession.workbench = {
          ...localSession.workbench,
          caseId: 'C01',
          methodId: selectedMethod ?? (routeStep === 'decision' ? 'M12' : 'M01'),
          lane: 'canonical',
          variant: 'nominal',
          seed: (seedCursor ?? 0) + 1,
        };
        navigate('/app?mode=advanced');
      }}
      labels={{
        steps: { en: 'Story steps', es: 'Etapas del recorrido' },
        previous: { en: 'Previous', es: 'Anterior' },
        next: { en: 'Next', es: 'Siguiente' },
        play: { en: 'Play', es: 'Reproducir' },
        pause: { en: 'Pause', es: 'Pausar' },
        exit: { en: 'Return to workbench', es: 'Volver al banco de trabajo' },
      }}
    />
  );
}

export default function Story() {
  const saved = localSession.workbench;
  const savedMethod = typeof saved?.methodId === 'string' ? saved.methodId : 'decide';
  const savedSeed = typeof saved?.seed === 'number' ? saved.seed : 1;
  const initial = {
    selectedId: savedMethod,
    cursor: Math.max(0, Math.min(9, savedSeed - 1)),
  };
  return (
    <LinkedViewProvider initial={initial}>
      <StoryContent />
    </LinkedViewProvider>
  );
}
