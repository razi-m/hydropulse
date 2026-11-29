import { ReactNode, useRef, useState } from 'react';
import {
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from 'framer-motion';

export function ScrollProgressBar() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 140,
    damping: 26,
    restDelta: 0.001,
  });
  return (
    <motion.div
      className="scrollProgressBar"
      style={{ scaleX, transformOrigin: '0% 50%' }}
      aria-hidden="true"
    />
  );
}

/** Without an observer a reveal could never finish, so content renders in its final state. */
const canObserve = typeof IntersectionObserver !== 'undefined';

const wordVariants = {
  hidden: { y: '100%', opacity: 0 },
  visible: (i: number) => ({
    y: '0%',
    opacity: 1,
    transition: {
      duration: 0.55,
      delay: i * 0.04,
      ease: [0.22, 1, 0.36, 1] as const,
    },
  }),
};

export function WordReveal({
  text,
  accentWord,
  className = '',
  immediate = false,
}: {
  text: string;
  accentWord?: string;
  className?: string;
  immediate?: boolean;
}) {
  const reduce = useReducedMotion();
  const words = text.split(' ');

  if (reduce || !canObserve) {
    return (
      <span className={className}>
        {words.map((w, i) => (
          <span key={i}>
            {accentWord && w.toLowerCase().includes(accentWord.toLowerCase()) ? (
              <em>{w}</em>
            ) : (
              w
            )}
            {i < words.length - 1 ? ' ' : ''}
          </span>
        ))}
      </span>
    );
  }

  return (
    <motion.span
      className={`wordRevealWrap ${className}`}
      initial="hidden"
      animate={immediate ? 'visible' : undefined}
      whileInView={immediate ? undefined : 'visible'}
      viewport={{ once: true, amount: 0.05 }}
    >
      {words.map((word, idx) => {
        const isAccent =
          accentWord && word.toLowerCase().includes(accentWord.toLowerCase());
        return (
          <span key={`${word}-${idx}`} className="wordMask">
            <motion.span
              className="wordInner"
              custom={idx}
              variants={wordVariants}
            >
              {isAccent ? <em>{word}</em> : word}
            </motion.span>
            {idx < words.length - 1 ? '\u00A0' : ''}
          </span>
        );
      })}
    </motion.span>
  );
}

export function RevealBlock({
  children,
  delay = 0,
  className = '',
  y = 22,
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  y?: number;
}) {
  const reduce = useReducedMotion();
  if (reduce || !canObserve) return <div className={className}>{children}</div>;
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.02 }}
      transition={{ duration: 0.65, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}

export function TiltCard({
  children,
  className = '',
}: {
  children: ReactNode;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 50, gy: 50 });

  const onMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (reduce || !ref.current || e.pointerType !== 'mouse') return;
    // Hold the card still while the pointer is on a form control.
    if ((e.target as Element).closest('input,select,textarea')) return;
    const rect = ref.current.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - py) * 6,
      ry: (px - 0.5) * 6,
      gx: px * 100,
      gy: py * 100,
    });
  };

  return (
    <motion.div
      ref={ref}
      className={`tiltCard ${className}`}
      onPointerMove={onMove}
      onPointerLeave={() => setTilt({ rx: 0, ry: 0, gx: 50, gy: 50 })}
      animate={{ rotateX: tilt.rx, rotateY: tilt.ry }}
      transition={{ type: 'spring', stiffness: 260, damping: 24 }}
      style={{
        transformStyle: 'preserve-3d',
        backgroundImage: `radial-gradient(circle at ${tilt.gx}% ${tilt.gy}%, rgba(120,184,255,0.12), transparent 52%)`,
      }}
    >
      {children}
    </motion.div>
  );
}

export function ParallaxHeroVisual({ children }: { children: ReactNode }) {
  const reduce = useReducedMotion();
  const { scrollY } = useScroll();
  const y = useTransform(scrollY, [0, 650], [0, reduce ? 0 : 75]);
  const scale = useTransform(scrollY, [0, 650], [1, reduce ? 1 : 0.92]);
  const rotate = useTransform(scrollY, [0, 650], [0, reduce ? 0 : 8]);

  return (
    <motion.div style={{ y, scale, rotate }} className="heroParallaxLayer">
      {children}
    </motion.div>
  );
}
