import type { ReactNode } from 'react';

import { ContentContainer } from './ContentContainer';

const LAST_UPDATED = 'december 16, 2026';

export default function SmsPolicyScreen() {
  return (
    <ContentContainer>
      <h1 className="mb-4 text-2xl font-medium tracking-tight">sms policy</h1>
      <p className="text-muted mb-4 text-xs">last updated {LAST_UPDATED}</p>

      <p className="text-foreground mb-6 text-sm leading-relaxed">
        when you join pda and provide your phone number, you consent to receive text messages
        related to community events. pda doesn't send automated or bulk sms — messages come from
        real people in the community, sent from their own phones.
      </p>

      <Section heading="what we send">
        <ul className="text-foreground list-disc pl-5 text-sm leading-relaxed">
          <li>
            group texts from event hosts — an event host may start a group text with the members who
            are going, maybe going, waitlisted, or invited to their event, plus its co-hosts.
            everyone in the thread can see each other's phone numbers.
          </li>
          <li>
            event invitations, confirmations, and updates (e.g. location changes, reminders,
            cancellations) sent by hosts in those group texts
          </li>
          <li>
            one-time login links and welcome messages that an admin may text you personally (for
            password resets or initial onboarding)
          </li>
        </ul>
      </Section>

      <Section heading="what we don't send">
        <ul className="text-foreground list-disc pl-5 text-sm leading-relaxed">
          <li>automated or scheduled messages</li>
          <li>marketing or promotional messages</li>
          <li>third-party advertising</li>
        </ul>
      </Section>

      <Section heading="how we got your consent">
        <p className="text-foreground text-sm leading-relaxed">
          you provided your phone number when you submitted a join request and checked the box
          agreeing to receive sms about events. we record the date of consent on your join request.
        </p>
      </Section>

      <Section heading="how to opt out">
        <ul className="text-foreground list-disc pl-5 text-sm leading-relaxed">
          <li>leave or mute a group text any time using your phone's messaging app.</li>
          <li>
            ask a host or community organizer to stop including you in group texts — you can still
            rsvp and see event details on the site.
          </li>
          <li>contact a community organizer to remove your phone number entirely.</li>
        </ul>
      </Section>

      <Section heading="frequency">
        <p className="text-foreground text-sm leading-relaxed">
          group texts happen only when a host reaches out about their event. there's no scheduled or
          recurring sms.
        </p>
      </Section>

      <Section heading="cost">
        <p className="text-foreground text-sm leading-relaxed">
          standard message and data rates from your carrier may apply. pda does not charge for sms.
        </p>
      </Section>

      <Section heading="contact">
        <p className="text-foreground text-sm leading-relaxed">
          for questions about how we use your phone number, contact a vetting member or admin via
          the community.
        </p>
      </Section>
    </ContentContainer>
  );
}

function Section({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <section className="mb-6">
      <h2 className="text-foreground mb-2 text-sm font-medium tracking-wide">{heading}</h2>
      {children}
    </section>
  );
}
