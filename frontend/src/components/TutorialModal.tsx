import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, Bot, CheckCircle2, ShieldCheck, Compass, Wand2, X } from 'lucide-react'

interface TutorialModalProps {
  open: boolean
  onSkip: () => void
  onFinish: () => void
}

const STEPS = [
  {
    icon: Compass,
    badge: 'Welcome',
    title: 'Welcome to pagent',
    description:
      'Think of pagent as your private team of 7 AI helpers. They help you keep up with topics you care about, meet smart people, and write replies in your own voice.',
    tip: 'Your workspace is completely private — nobody else sees your notes, contacts, or drafts.',
  },
  {
    icon: Wand2,
    badge: 'Step 1',
    title: 'Tell pagent about you',
    description:
      'Type a quick note about what you are into, what you are building, or your skills. Your AI helper will automatically fill out your profile and pick sources to watch.',
    tip: 'Click "Tell pagent About You" on the home screen or in Profile & Sources anytime.',
  },
  {
    icon: Bot,
    badge: 'Step 2',
    title: 'Let your agents explore',
    description:
      'Click "Run 7-Agent Swarm" in the Agent Swarm tab to scan Reddit, Hacker News, GitHub, and RSS — or paste any LinkedIn / X post with "Capture LinkedIn / X".',
    tip: 'Your agents find interesting people, explain why each post matters, and write a first draft.',
  },
  {
    icon: ShieldCheck,
    badge: 'Step 3',
    title: "You're the boss",
    description:
      'pagent never posts anything without you. Review every reply or post idea, edit it if you want, and click Approve — pagent learns your style from every edit.',
    tip: 'You can replay this guide anytime using the "Tutorial" button in the sidebar.',
  },
]

export function TutorialModal({ open, onSkip, onFinish }: TutorialModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [stepIndex, setStepIndex] = useState(0)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (open && !dialog.open) {
      dialog.showModal()
    } else if (!open && dialog.open) {
      dialog.close()
    }
  }, [open])

  const step = STEPS[stepIndex]
  const Icon = step.icon
  const isLast = stepIndex === STEPS.length - 1

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog narrow"
      aria-labelledby="tutorial-dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        onSkip()
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 18,
        }}
      >
        <span className="badge badge-accent">{step.badge}</span>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={onSkip}
          aria-label="Skip tutorial"
        >
          Skip Tutorial <X size={15} />
        </button>
      </div>

      <div style={{ textAlign: 'center', padding: '10px 8px 18px' }}>
        <div
          style={{
            width: 56,
            height: 56,
            margin: '0 auto 16px',
            borderRadius: 14,
            background: 'var(--bg-surface-elevated)',
            border: '1px solid var(--border-subtle)',
            color: 'var(--text-primary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <Icon size={26} />
        </div>

        <h2 id="tutorial-dialog-title" style={{ margin: '0 0 10px', fontSize: 21 }}>
          {step.title}
        </h2>
        <p style={{ margin: '0 0 14px', fontSize: 14, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
          {step.description}
        </p>
        <div
          style={{
            padding: '10px 14px',
            borderRadius: 8,
            background: 'var(--bg-surface-elevated)',
            border: '1px solid var(--border-subtle)',
            fontSize: 12.5,
            color: 'var(--text-secondary)',
          }}
        >
          {step.tip}
        </div>
      </div>

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginTop: 12,
          paddingTop: 14,
          borderTop: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', gap: 6 }}>
          {STEPS.map((_, i) => (
            <span
              key={i}
              style={{
                width: i === stepIndex ? 20 : 8,
                height: 8,
                borderRadius: 999,
                background: i === stepIndex ? 'var(--text-primary)' : 'var(--border-strong)',
                transition: 'all 0.2s ease',
              }}
            />
          ))}
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          {stepIndex > 0 && (
            <button type="button" className="btn" onClick={() => setStepIndex((i) => i - 1)}>
              <ArrowLeft size={15} />
              Back
            </button>
          )}
          {!isLast ? (
            <button
              type="button"
              className="btn btn-primary"
              autoFocus
              onClick={() => setStepIndex((i) => i + 1)}
            >
              Next
              <ArrowRight size={15} />
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              autoFocus
              onClick={() => {
                setStepIndex(0)
                onFinish()
              }}
            >
              <CheckCircle2 size={15} />
              Finish &amp; Start
            </button>
          )}
        </div>
      </div>
    </dialog>
  )
}
