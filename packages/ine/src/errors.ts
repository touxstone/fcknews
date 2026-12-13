import type { ErrorCode } from '@fcknews/contract';

export class IneError extends Error {
  constructor(
    public readonly code: ErrorCode,
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'IneError';
  }
}
