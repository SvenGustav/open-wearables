import { useState } from 'react';
import { format } from 'date-fns';
import {
  Brain,
  Calendar,
  ChevronDown,
  ChevronUp,
  Dumbbell,
  Loader2,
  Plus,
  RotateCcw,
  Target,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { SectionHeader } from '@/components/common/section-header';
import {
  useTrainingPlans,
  useGenerateTrainingPlan,
  useWorkoutReviews,
  useGenerateWorkoutReview,
} from '@/hooks/api/use-personal-trainer';
import {
  parseMarkdown,
  type Block,
  type Inline,
} from '@/lib/utils/trainer-markdown';
import type {
  TrainingPlanResponse,
  WorkoutReviewResponse,
} from '@/lib/api/types';

interface PersonalTrainerSectionProps {
  userId: string;
}

// ── Helper components ──────────────────────────────────────────────────────────

function InlineText({ parts }: { parts: Inline[] }) {
  return parts.map((part, i) => {
    if (part.style === 'bold')
      return (
        <strong key={i} className="font-semibold text-white">
          {part.text}
        </strong>
      );
    if (part.style === 'italic') return <em key={i}>{part.text}</em>;
    if (part.style === 'code')
      return (
        <code key={i} className="rounded bg-zinc-800 px-1 text-xs">
          {part.text}
        </code>
      );
    return <span key={i}>{part.text}</span>;
  });
}

function MarkdownBlock({ block }: { block: Block }) {
  switch (block.type) {
    case 'heading':
      return (
        <p
          className={`text-white mt-4 ${block.level > 2 ? 'font-semibold' : 'font-bold'} ${
            block.level === 1 ? 'text-lg' : block.level === 2 ? 'text-base' : ''
          }`}
        >
          <InlineText parts={block.content} />
        </p>
      );
    case 'item':
      return (
        <p
          className="flex gap-2"
          style={{ paddingLeft: `${1 + block.indent}rem` }}
        >
          <span className="shrink-0">{block.marker}</span>
          <span>
            <InlineText parts={block.content} />
          </span>
        </p>
      );
    case 'table':
      return (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-zinc-700 text-white">
              <tr>
                {block.header.map((cell, i) => (
                  <th key={i} className="py-1.5 pr-4 font-semibold">
                    <InlineText parts={cell} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, i) => (
                <tr key={i} className="border-b border-zinc-800">
                  {row.map((cell, k) => (
                    <td key={k} className="py-1.5 pr-4 align-top">
                      <InlineText parts={cell} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case 'rule':
      return <hr className="border-zinc-800" />;
    default:
      return (
        <p>
          <InlineText parts={block.content} />
        </p>
      );
  }
}

function MarkdownContent({ content }: { content: string }) {
  return (
    <div className="text-sm text-zinc-300 space-y-1.5 leading-relaxed">
      {parseMarkdown(content).map((block, i) => (
        <MarkdownBlock key={i} block={block} />
      ))}
    </div>
  );
}

// ── Training Plan Row ──────────────────────────────────────────────────────────

function TrainingPlanRow({ plan }: { plan: TrainingPlanResponse }) {
  const [expanded, setExpanded] = useState(false);
  const goalLabel = plan.goal.replace(/_/g, ' ');

  return (
    <div className="border border-zinc-800 rounded-lg overflow-hidden">
      <button
        type="button"
        aria-expanded={expanded}
        className="w-full flex items-center gap-4 px-4 py-3 hover:bg-zinc-800/50 transition-colors text-left"
        onClick={() => setExpanded((prev) => !prev)}
      >
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <Target className="w-4 h-4 text-blue-400 shrink-0" />
          <span className="text-sm font-medium text-white capitalize truncate">
            {goalLabel}
          </span>
          <Badge variant="secondary" className="shrink-0 text-xs">
            {plan.duration_weeks}w · {plan.sessions_per_week}×/week
          </Badge>
        </div>
        <div className="flex items-center gap-3 shrink-0 text-zinc-400">
          <span className="text-xs">
            {format(new Date(plan.created_at), 'MMM d, yyyy')}
          </span>
          {expanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>

      {expanded && (
        <div className="px-4 pb-4 pt-2 border-t border-zinc-800">
          <MarkdownContent content={plan.content} />
          <p className="mt-3 text-xs text-zinc-500">
            Generated by {plan.ai_model}
          </p>
        </div>
      )}
    </div>
  );
}

// ── New Training Plan Dialog ───────────────────────────────────────────────────

const GOALS = [
  { value: 'fat_loss', label: 'Fat Loss' },
  { value: 'muscle_gain', label: 'Muscle Gain' },
  { value: 'endurance', label: 'Endurance' },
  { value: 'general_fitness', label: 'General Fitness' },
];

function NewPlanDialog({
  userId,
  open,
  onClose,
}: {
  userId: string;
  open: boolean;
  onClose: () => void;
}) {
  const [goal, setGoal] = useState('general_fitness');
  const [durationWeeks, setDurationWeeks] = useState(4);
  const [sessionsPerWeek, setSessionsPerWeek] = useState(3);
  const [notes, setNotes] = useState('');

  const { mutate, isPending } = useGenerateTrainingPlan(userId);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutate(
      {
        goal,
        duration_weeks: durationWeeks,
        sessions_per_week: sessionsPerWeek,
        notes: notes.trim() || null,
      },
      { onSuccess: onClose }
    );
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Generate Training Plan</DialogTitle>
          <DialogDescription>
            Based on the goal, schedule and notes below, and the age and gender
            in the profile. A local model can need a few minutes.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4 mt-2">
          {/* Goal */}
          <div className="space-y-1.5">
            <Label>Goal</Label>
            <div className="flex flex-wrap gap-2">
              {GOALS.map((g) => (
                <button
                  key={g.value}
                  type="button"
                  aria-pressed={goal === g.value}
                  onClick={() => setGoal(g.value)}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium border transition-colors ${
                    goal === g.value
                      ? 'bg-blue-600 border-blue-500 text-white'
                      : 'border-zinc-700 text-zinc-400 hover:border-zinc-500'
                  }`}
                >
                  {g.label}
                </button>
              ))}
            </div>
          </div>

          {/* Duration */}
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="duration">Duration (weeks)</Label>
              <Input
                id="duration"
                type="number"
                min={1}
                max={52}
                value={durationWeeks}
                onChange={(e) => setDurationWeeks(Number(e.target.value))}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="sessions">Sessions / week</Label>
              <Input
                id="sessions"
                type="number"
                min={1}
                max={7}
                value={sessionsPerWeek}
                onChange={(e) => setSessionsPerWeek(Number(e.target.value))}
              />
            </div>
          </div>

          {/* Notes */}
          <div className="space-y-1.5">
            <Label htmlFor="plan-notes">Notes (optional)</Label>
            <Input
              id="plan-notes"
              placeholder="Injuries, preferred equipment, schedule constraints…"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              maxLength={1000}
            />
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isPending}>
              {isPending ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Generating…
                </>
              ) : (
                <>
                  <Brain className="w-4 h-4 mr-2" />
                  Generate
                </>
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ── Workout Review Row ─────────────────────────────────────────────────────────

function WorkoutReviewRow({ review }: { review: WorkoutReviewResponse }) {
  const [expanded, setExpanded] = useState(false);
  const label = review.workout_type?.replace(/_/g, ' ') ?? 'Workout';

  return (
    <div className="border border-zinc-800 rounded-lg overflow-hidden">
      <button
        type="button"
        aria-expanded={expanded}
        className="w-full flex items-center gap-4 px-4 py-3 hover:bg-zinc-800/50 transition-colors text-left"
        onClick={() => setExpanded((prev) => !prev)}
      >
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <Dumbbell className="w-4 h-4 text-emerald-400 shrink-0" />
          <span className="text-sm font-medium text-white capitalize truncate">
            {label}
          </span>
          {review.workout_external_id && (
            <Badge variant="outline" className="shrink-0 text-xs text-zinc-500">
              #{review.workout_external_id.slice(0, 8)}
            </Badge>
          )}
        </div>
        <div className="flex items-center gap-3 shrink-0 text-zinc-400">
          <span className="text-xs">
            {format(new Date(review.created_at), 'MMM d, yyyy')}
          </span>
          {expanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>

      {expanded && (
        <div className="px-4 pb-4 pt-2 border-t border-zinc-800">
          <MarkdownContent content={review.content} />
          <p className="mt-3 text-xs text-zinc-500">
            Generated by {review.ai_model}
          </p>
        </div>
      )}
    </div>
  );
}

// ── New Workout Review Dialog ──────────────────────────────────────────────────

const EMPTY_REVIEW = {
  workout_type: '',
  workout_external_id: '',
  duration_seconds: '',
  distance_meters: '',
  avg_heart_rate: '',
  max_heart_rate: '',
  energy_burned_kcal: '',
  avg_speed_ms: '',
  total_elevation_gain_m: '',
  average_watts: '',
  notes: '',
};

// The API takes whole numbers for these
const WHOLE_NUMBERS: (keyof typeof EMPTY_REVIEW)[] = [
  'duration_seconds',
  'max_heart_rate',
];

function NewReviewDialog({
  userId,
  open,
  onClose,
}: {
  userId: string;
  open: boolean;
  onClose: () => void;
}) {
  const [form, setForm] = useState(EMPTY_REVIEW);

  const { mutate, isPending } = useGenerateWorkoutReview(userId);

  const num = (v: string) => (v.trim() === '' ? null : Number(v));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutate(
      {
        workout_type: form.workout_type.trim() || null,
        workout_external_id: form.workout_external_id.trim() || null,
        duration_seconds: num(form.duration_seconds),
        distance_meters: num(form.distance_meters),
        avg_heart_rate: num(form.avg_heart_rate),
        max_heart_rate: num(form.max_heart_rate),
        energy_burned_kcal: num(form.energy_burned_kcal),
        avg_speed_ms: num(form.avg_speed_ms),
        total_elevation_gain_m: num(form.total_elevation_gain_m),
        average_watts: num(form.average_watts),
        notes: form.notes.trim() || null,
      },
      {
        onSuccess: () => {
          setForm(EMPTY_REVIEW);
          onClose();
        },
      }
    );
  };

  const field = (
    label: string,
    key: keyof typeof form,
    placeholder: string,
    type: string = 'number'
  ) => (
    <div className="space-y-1">
      <Label htmlFor={`review-${key}`} className="text-xs text-zinc-400">
        {label}
      </Label>
      <Input
        id={`review-${key}`}
        type={type}
        {...(type === 'number'
          ? { min: 0, step: WHOLE_NUMBERS.includes(key) ? 1 : 'any' }
          : { maxLength: 50 })}
        placeholder={placeholder}
        value={form[key]}
        onChange={(e) =>
          setForm((prev) => ({ ...prev, [key]: e.target.value }))
        }
      />
    </div>
  );

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Review Workout</DialogTitle>
          <DialogDescription>
            Fill in at least one metric. A local model can need a few minutes.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-3 mt-2">
          <div className="grid grid-cols-2 gap-3">
            {field('Workout Type', 'workout_type', 'running, cycling…', 'text')}
            {field('External ID', 'workout_external_id', 'optional', 'text')}
            {field('Duration (s)', 'duration_seconds', '3600')}
            {field('Distance (m)', 'distance_meters', '10000')}
            {field('Avg HR (bpm)', 'avg_heart_rate', '145')}
            {field('Max HR (bpm)', 'max_heart_rate', '178')}
            {field('Calories (kcal)', 'energy_burned_kcal', '500')}
            {field('Avg Speed (m/s)', 'avg_speed_ms', '3.5')}
            {field('Elevation (m)', 'total_elevation_gain_m', '250')}
            {field('Avg Watts', 'average_watts', '220')}
          </div>

          <div className="space-y-1">
            <Label htmlFor="review-notes" className="text-xs text-zinc-400">
              Notes (optional)
            </Label>
            <Input
              id="review-notes"
              placeholder="How did it feel? Any context for the coach…"
              value={form.notes}
              onChange={(e) =>
                setForm((prev) => ({ ...prev, notes: e.target.value }))
              }
              maxLength={1000}
            />
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isPending}>
              {isPending ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Analysing…
                </>
              ) : (
                <>
                  <Brain className="w-4 h-4 mr-2" />
                  Analyse
                </>
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ── Main Section ───────────────────────────────────────────────────────────────

export function PersonalTrainerSection({
  userId,
}: PersonalTrainerSectionProps) {
  const [subTab, setSubTab] = useState<'plans' | 'reviews'>('plans');
  const [newPlanOpen, setNewPlanOpen] = useState(false);
  const [newReviewOpen, setNewReviewOpen] = useState(false);

  const {
    data: plansData,
    isLoading: plansLoading,
    refetch: refetchPlans,
  } = useTrainingPlans(userId, { limit: 100 });

  const {
    data: reviewsData,
    isLoading: reviewsLoading,
    refetch: refetchReviews,
  } = useWorkoutReviews(userId, { limit: 100 });

  const plans = plansData?.items ?? [];
  const reviews = reviewsData?.items ?? [];
  const planCount = plansData?.total ?? 0;
  const reviewCount = reviewsData?.total ?? 0;

  return (
    <div className="space-y-0">
      <SectionHeader
        title="Personal Trainer (AI)"
        rightContent={
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              aria-label="Refresh"
              onClick={() =>
                subTab === 'plans' ? refetchPlans() : refetchReviews()
              }
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </Button>
            <Button
              size="sm"
              onClick={() =>
                subTab === 'plans'
                  ? setNewPlanOpen(true)
                  : setNewReviewOpen(true)
              }
            >
              <Plus className="w-3.5 h-3.5 mr-1" />
              {subTab === 'plans' ? 'New Plan' : 'Review Workout'}
            </Button>
          </div>
        }
      />

      <Tabs
        value={subTab}
        onValueChange={(v) => setSubTab(v as 'plans' | 'reviews')}
        className="px-6 pt-4"
      >
        <TabsList className="mb-4">
          <TabsTrigger value="plans" className="flex items-center gap-1.5">
            <Calendar className="w-3.5 h-3.5" />
            Training Plans
            {planCount > 0 && (
              <Badge variant="secondary" className="ml-1 text-xs">
                {planCount}
              </Badge>
            )}
          </TabsTrigger>
          <TabsTrigger value="reviews" className="flex items-center gap-1.5">
            <Dumbbell className="w-3.5 h-3.5" />
            Workout Reviews
            {reviewCount > 0 && (
              <Badge variant="secondary" className="ml-1 text-xs">
                {reviewCount}
              </Badge>
            )}
          </TabsTrigger>
        </TabsList>

        {/* Training Plans */}
        <TabsContent value="plans">
          {plansLoading ? (
            <div className="flex items-center justify-center py-12 text-zinc-400">
              <Loader2 className="w-5 h-5 animate-spin mr-2" />
              Loading plans…
            </div>
          ) : plans.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-zinc-400 gap-3">
              <Target className="w-10 h-10 opacity-30" />
              <p className="text-sm">No training plans yet.</p>
              <Button size="sm" onClick={() => setNewPlanOpen(true)}>
                <Plus className="w-3.5 h-3.5 mr-1" />
                Generate First Plan
              </Button>
            </div>
          ) : (
            <div className="space-y-3 pb-6">
              {plans.map((plan) => (
                <TrainingPlanRow key={plan.id} plan={plan} />
              ))}
            </div>
          )}
        </TabsContent>

        {/* Workout Reviews */}
        <TabsContent value="reviews">
          {reviewsLoading ? (
            <div className="flex items-center justify-center py-12 text-zinc-400">
              <Loader2 className="w-5 h-5 animate-spin mr-2" />
              Loading reviews…
            </div>
          ) : reviews.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-zinc-400 gap-3">
              <Dumbbell className="w-10 h-10 opacity-30" />
              <p className="text-sm">No workout reviews yet.</p>
              <Button size="sm" onClick={() => setNewReviewOpen(true)}>
                <Plus className="w-3.5 h-3.5 mr-1" />
                Review a Workout
              </Button>
            </div>
          ) : (
            <div className="space-y-3 pb-6">
              {reviews.map((review) => (
                <WorkoutReviewRow key={review.id} review={review} />
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>

      <NewPlanDialog
        userId={userId}
        open={newPlanOpen}
        onClose={() => setNewPlanOpen(false)}
      />
      <NewReviewDialog
        userId={userId}
        open={newReviewOpen}
        onClose={() => setNewReviewOpen(false)}
      />
    </div>
  );
}
