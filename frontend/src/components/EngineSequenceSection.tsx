import { useRef, useState } from 'react';
import { motion, useScroll, useMotionValueEvent } from 'framer-motion';
import { Activity, Droplets, Gauge, Layers3, ShieldAlert } from 'lucide-react';
import { RevealBlock, WordReveal } from './MotionPrimitives';

const ENGINES = [
  {
    code: 'ENGINE 01 · MODULE A',
    title: 'Groundwater Trend Forecasting',
    subtitle: '7, 15 & 30-day aquifer depth projections',
    desc: 'Compares a transparent Linear Regression baseline against rainfall-coupled SARIMA / Prophet seasonal decomposition to separate true extraction decline from temporary monsoon rebound.',
    bullets: [
      'Inputs: Historical depth (m bgl), Open-Meteo rainfall, temperature & seasonality',
      'Outputs: Predicted depth, depletion rate (m/yr) & 80% uncertainty bands',
      'Validation: Chronological train-test split (MAE, RMSE, MASE)',
    ],
    badge: 'Time-Series Engine',
    accent: '#38bdf8',
    icon: Activity,
  },
  {
    code: 'ENGINE 02 · MODULE B',
    title: 'Borewell Failure Risk Prediction',
    subtitle: 'Vulnerability scoring before dry-out',
    desc: 'Evaluates borewell stress from groundwater drawdown rate, pumping duty cycle, rated vs current yield, and local extraction density. Uses transparent indicator scoring when historical failure labels are absent.',
    bullets: [
      'Inputs: Water depth, depletion velocity, pumping hours/day & yield drop',
      'Outputs: Low / Medium / High risk tier, factor attribution & preventive plan',
      'Integrity: Never fabricates random failure labels as trained ML',
    ],
    badge: 'Risk Classification',
    accent: '#f59e0b',
    icon: ShieldAlert,
  },
  {
    code: 'ENGINE 03 · MODULE C',
    title: 'Community Water Stress Assessment',
    subtitle: 'Complete neighbourhood water balance',
    desc: 'A locality can have active borewells and still face acute shortages. Module C computes true community Water Deficit and Water Stress Index (WSI) across municipal, borewell, tanker and recycled supply.',
    bullets: [
      'Equation: WSI = [max(0, Demand − Supply) / Demand] × 100',
      'Outputs: Daily deficit (MLD), tanker reliance & 30-day forward stress',
      'Action: Prioritises HMWSSB tanker routing & recharge interventions',
    ],
    badge: 'Water Balance Engine',
    accent: '#ef4444',
    icon: Gauge,
  },
  {
    code: 'INTEGRATED LAYER',
    title: 'Hyderabad Decision Support',
    subtitle: 'Geospatial intelligence without conflation',
    desc: 'Combines all three engines onto 145 real GHMC wards without collapsing depth, borewell probability and water stress into one scientifically misleading score.',
    bullets: [
      'Red (less water / high stress) → Amber (watch) → Green (healthy surplus)',
      'Ward-level inspection across West, Central, North, East & South GHMC zones',
      'Communicates forecast uncertainty & data provenance transparently',
    ],
    badge: 'GHMC Geospatial Layer',
    accent: '#10b981',
    icon: Layers3,
  },
];

export function EngineSequenceSection() {
  const sectionRef = useRef<HTMLElement>(null);
  const [activeIdx, setActiveIdx] = useState(0);

  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ['start center', 'end center'],
  });

  useMotionValueEvent(scrollYProgress, 'change', (latest) => {
    const idx = Math.min(
      ENGINES.length - 1,
      Math.max(0, Math.floor(latest * ENGINES.length))
    );
    setActiveIdx(idx);
  });

  const active = ENGINES[activeIdx];
  const ActiveIcon = active.icon;

  return (
    <section className="section engineSequence" id="architecture" ref={sectionRef}>
      <div className="wrap">
        <div className="sectionTitle">
          <div>
            <label>03 / THREE-ENGINE ARCHITECTURE</label>
            <h2>
              <WordReveal
                text="Three independent engines. One clear Hyderabad signal."
                accentWord="Hyderabad"
              />
            </h2>
          </div>
          <p>
            Scroll through how Hydro-Pulse transforms raw environmental records into
            ward-level groundwater, borewell and water-stress intelligence.
          </p>
        </div>

        <div className="pinnedGrid">
          {/* Sticky left visual stage */}
          <div className="pinnedStage">
            <motion.div
              key={active.code}
              className="stageCard panel"
              initial={{ opacity: 0.4, scale: 0.97, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
              style={{ borderColor: `${active.accent}66` }}
            >
              <div className="stageHeader">
                <span className="stageTag" style={{ color: active.accent }}>
                  ● {active.code}
                </span>
                <span className="stageBadge">{active.badge}</span>
              </div>

              <div className="stageVisualOrb">
                <div
                  className="stageGlow"
                  style={{
                    background: `radial-gradient(circle, ${active.accent}44, transparent 70%)`,
                  }}
                />
                <div
                  className="stageRing"
                  style={{ borderColor: `${active.accent}88` }}
                >
                  <ActiveIcon size={36} style={{ color: active.accent }} />
                </div>
                <div className="stageProgressPills">
                  {ENGINES.map((e, i) => (
                    <button
                      key={e.code}
                      type="button"
                      onClick={() => setActiveIdx(i)}
                      className={i === activeIdx ? 'active' : ''}
                      style={
                        i === activeIdx
                          ? { background: active.accent, borderColor: active.accent }
                          : undefined
                      }
                      aria-label={e.title}
                    />
                  ))}
                </div>
              </div>

              <h3>{active.title}</h3>
              <p className="stageSub">{active.subtitle}</p>
              <p className="stageDesc">{active.desc}</p>

              <ul className="stageBullets">
                {active.bullets.map((b) => (
                  <li key={b}>
                    <Droplets size={12} style={{ color: active.accent }} />
                    <span>{b}</span>
                  </li>
                ))}
              </ul>
            </motion.div>
          </div>

          {/* Right scrollable step cards */}
          <div className="stageSteps">
            {ENGINES.map((engine, idx) => {
              const Icon = engine.icon;
              const isCurrent = idx === activeIdx;
              return (
                <RevealBlock key={engine.code} delay={idx * 0.06}>
                  <button
                    type="button"
                    onClick={() => setActiveIdx(idx)}
                    className={`engineStepCard panel ${isCurrent ? 'active' : ''}`}
                    style={
                      isCurrent
                        ? {
                            borderColor: engine.accent,
                            boxShadow: `0 18px 45px ${engine.accent}22`,
                          }
                        : undefined
                    }
                  >
                    <div className="engineStepTop">
                      <span>{engine.code}</span>
                      <i style={{ color: engine.accent }}>
                        <Icon size={18} />
                      </i>
                    </div>
                    <h4>{engine.title}</h4>
                    <p>{engine.desc}</p>
                  </button>
                </RevealBlock>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
