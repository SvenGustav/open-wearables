import { apiClient } from '../client';
import { API_ENDPOINTS } from '../config';
import type {
  TrainerListResponse,
  TrainingPlanRequest,
  TrainingPlanResponse,
  WorkoutReviewRequest,
  WorkoutReviewResponse,
} from '../types';

export const personalTrainerService = {
  // ── Training Plans ─────────────────────────────────────────────────────────

  async getTrainingPlans(
    userId: string,
    params?: { limit?: number; offset?: number }
  ): Promise<TrainerListResponse<TrainingPlanResponse>> {
    const searchParams = new URLSearchParams();
    if (params?.limit !== undefined)
      searchParams.set('limit', String(params.limit));
    if (params?.offset !== undefined)
      searchParams.set('offset', String(params.offset));
    const qs = searchParams.toString();
    const url = `${API_ENDPOINTS.userTrainingPlans(userId)}${qs ? `?${qs}` : ''}`;
    return apiClient.get<TrainerListResponse<TrainingPlanResponse>>(url);
  },

  async getTrainingPlan(
    userId: string,
    planId: string
  ): Promise<TrainingPlanResponse> {
    return apiClient.get<TrainingPlanResponse>(
      API_ENDPOINTS.userTrainingPlanDetail(userId, planId)
    );
  },

  async generateTrainingPlan(
    userId: string,
    data: TrainingPlanRequest
  ): Promise<TrainingPlanResponse> {
    return apiClient.post<TrainingPlanResponse>(
      API_ENDPOINTS.userTrainingPlans(userId),
      data
    );
  },

  // ── Workout Reviews ────────────────────────────────────────────────────────

  async getWorkoutReviews(
    userId: string,
    params?: { limit?: number; offset?: number }
  ): Promise<TrainerListResponse<WorkoutReviewResponse>> {
    const searchParams = new URLSearchParams();
    if (params?.limit !== undefined)
      searchParams.set('limit', String(params.limit));
    if (params?.offset !== undefined)
      searchParams.set('offset', String(params.offset));
    const qs = searchParams.toString();
    const url = `${API_ENDPOINTS.userWorkoutReviews(userId)}${qs ? `?${qs}` : ''}`;
    return apiClient.get<TrainerListResponse<WorkoutReviewResponse>>(url);
  },

  async generateWorkoutReview(
    userId: string,
    data: WorkoutReviewRequest
  ): Promise<WorkoutReviewResponse> {
    return apiClient.post<WorkoutReviewResponse>(
      API_ENDPOINTS.userWorkoutReviews(userId),
      data
    );
  },
};
