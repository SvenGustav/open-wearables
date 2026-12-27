import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { personalTrainerService } from './personal-trainer.service';

const plan = { goal: 'endurance', duration_weeks: 4, sessions_per_week: 3 };
const fetchMock = vi.fn<typeof fetch>();

describe('generating with a slow local model', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  it('asks the model once, also when it fails', async () => {
    fetchMock.mockImplementation(async () =>
      Response.json({ detail: 'The model returned no text.' }, { status: 502 })
    );
    const result = personalTrainerService
      .generateTrainingPlan('user', plan)
      .catch((error: Error) => error.message);
    await vi.advanceTimersByTimeAsync(20_000);
    expect(await result).toBe('The model returned no text.');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('waits for an answer that takes four minutes', async () => {
    fetchMock.mockImplementation(
      (_url, options) =>
        new Promise((resolve, reject) => {
          setTimeout(() => resolve(Response.json({ id: 'plan' })), 240_000);
          options?.signal?.addEventListener('abort', () =>
            reject(new DOMException('Aborted', 'AbortError'))
          );
        })
    );
    const result = personalTrainerService
      .generateTrainingPlan('user', plan)
      .catch((error: Error) => error.message);
    await vi.advanceTimersByTimeAsync(240_000);
    expect(await result).toEqual({ id: 'plan' });
  });
});
