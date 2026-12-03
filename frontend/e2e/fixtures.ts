import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import type { BrowserContext } from '@playwright/test';

export interface SeedScenarioMap {
  member: {
    event_id: string;
    event_title: string;
    event_location: string;
    user_phone: string;
    user_password: string;
    access_token: string;
  };
  'public-new': { event_id: string; event_title: string; event_location: string };
  'public-recognized': { event_id: string; event_title: string; user_phone: string };
  'public-returning': {
    event_id: string;
    event_title: string;
    user_phone: string;
    rsvp_token: string;
  };
  comments: { event_id: string; event_title: string; rsvp_token: string };
  'my-rsvps': { event_id: string; event_title: string; rsvp_token: string };
  'live-updates': {
    event_id: string;
    event_title: string;
    user_a_phone: string;
    user_a_password: string;
    user_b_phone: string;
    user_b_password: string;
  };
  'member-screens': {
    password: string;
    seed_phone: string;
    seed_token: string;
    jamie_id: string;
    jamie_token: string;
    ash_phone: string;
    digest_html: string;
    event_id: string;
    calendar_date: string;
    guest_token: string;
    hike_id: string;
    admin_phone: string;
    reset_phone: string;
    consent_phone: string;
    survey_id: string;
    doc_id: string;
    idea_wall_id: string;
  };
  'attendance-report': {
    event_id: string;
    event_title: string;
    refresh_token: string;
    attended_name: string;
    no_show_name: string;
    canceled_name: string;
  };
  'attendance-analytics': {
    refresh_token: string;
    search: string;
    compliant_name: string;
    at_risk_name: string;
  };
  'waitlist-screens': { password: string; wren_phone: string; guest_token: string };
  'event-feedback': { event_title: string; question_label: string; feedback_url: string };
  'view-planner': { refresh_token: string };
}

export type SeedScenario = keyof SeedScenarioMap;

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '../..');
const BACKEND_DIR = path.resolve(ROOT_DIR, 'backend');
const BASE_URL = process.env.BASE_URL ?? 'http://localhost:3000';

function resolveDatabaseUrl(): string {
  // falls back to per-worktree postgres (make dev-pg) when DATABASE_URL is unset locally
  if (process.env.DATABASE_URL) {
    return process.env.DATABASE_URL;
  }
  return execFileSync('./scripts/dev_pg_db.sh', ['url'], {
    cwd: ROOT_DIR,
    encoding: 'utf-8',
  }).trim();
}

export function seed<S extends SeedScenario>(scenario: S): SeedScenarioMap[S] {
  const output = execFileSync('uv', ['run', 'python', 'manage.py', 'e2e_seed', scenario], {
    cwd: BACKEND_DIR,
    encoding: 'utf-8',
    env: { ...process.env, DATABASE_URL: resolveDatabaseUrl() },
  });
  return JSON.parse(output.trim()) as SeedScenarioMap[S];
}

// Logs in via the refresh cookie the SPA boots from — UI login is capped at 5/min per IP.
export async function signInWithToken(context: BrowserContext, refreshToken: string) {
  await context.addCookies([
    {
      name: 'refresh_token',
      value: refreshToken,
      url: BASE_URL,
      httpOnly: true,
      sameSite: 'Lax',
      secure: BASE_URL.startsWith('https'),
    },
  ]);
}
