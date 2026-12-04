"use client";

/**
 * Rentillect — Landlord Tenancy Messages Page (Phase 7 / Module 9)
 */

import { Suspense } from "react";
import { TenancyChatHub } from "@/components/chat/TenancyChatHub";

export default function LandlordChatPage() {
  return (
    <Suspense
      fallback={
        <div className="py-12 text-xs text-muted-foreground">
          Loading messages...
        </div>
      }
    >
      <TenancyChatHub viewerRole="landlord" />
    </Suspense>
  );
}
