import { useMutation, useQuery } from '@tanstack/react-query';
import { personalTrainerService } from '@/lib/api/services/personal-trainer.service';
import type {
  TrainingPlanRequest,
  WorkoutReviewRequest,
} from '@/lib/api/types';
import { queryKeys } from '@/lib/query/keys';
import { queryClient } from '@/lib/query/client';
import { toast } from 'sonner';

// ── Training Plans ─────────────────────────────────────────────────────────────

export function useTrainingPlans(
  userId: string,
  params?: { limit?: number; offset?: number }
) {
  return useQuery({
    queryKey: queryKeys.trainer.plans(userId),
    queryFn: () => personalTrainerService.getTrainingPlans(userId, params),
    enabled: !!userId,
  });
}

export function useGenerateTrainingPlan(userId: string) {
  return useMutation({
    mutationFn: (data: TrainingPlanRequest) =>
      personalTrainerService.generateTrainingPlan(userId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.trainer.plans(userId),
      });
      toast.success('Training plan generated!');
    },
    onError: (error: unknown) => {
      const message =
        error instanceof Error ? error.message : 'Failed to generate plan';
      toast.error(message);
    },
  });
}

// ── Workout Reviews ────────────────────────────────────────────────────────────

export function useWorkoutReviews(
  userId: string,
  params?: { limit?: number; offset?: number }
) {
  return useQuery({
    queryKey: queryKeys.trainer.reviews(userId),
    queryFn: () => personalTrainerService.getWorkoutReviews(userId, params),
    enabled: !!userId,
  });
}

export function useGenerateWorkoutReview(userId: string) {
  return useMutation({
    mutationFn: (data: WorkoutReviewRequest) =>
      personalTrainerService.generateWorkoutReview(userId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.trainer.reviews(userId),
      });
      toast.success('Workout reviewed!');
    },
    onError: (error: unknown) => {
      const message =
        error instanceof Error ? error.message : 'Failed to generate review';
      toast.error(message);
    },
  });
}
