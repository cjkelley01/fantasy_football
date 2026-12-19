import {fireEvent,render,screen} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {api} from "./lib/api";
import {RetainedTransactionFreshness} from "./RetainedTransactionFreshness";
import type {TransactionFreshness} from "./types/api";

afterEach(()=>vi.restoreAllMocks());

const original={snapshot_id:"original",canonical_sha256:"source-sha",retrieved_at_utc:"2026-12-12T12:00:00Z"};
const assessment={
  disposition:"insufficient_evidence",reasons:["retained_trade_achieved_precision_unverified"],
  exact_request_identity:true,retained_identity_verified:true,
  retained_coverage_complete:true,retained_precision_reached:null,
};
const receipt:TransactionFreshness={
  run_id:"run",request_sha256:"request",candidate_id:null,
  original_source:original,latest_verified_source:{...original,snapshot_id:"latest"},
  freshness:"earlier",original_assessment:assessment,
  latest_assessment:{...assessment,exact_request_identity:false,reasons:["verified_publication_lineage_required"]},
};

it("checks freshness on demand and keeps earlier evidence and missing precision explicit",async()=>{
  const lookup=vi.spyOn(api,"transactionFreshness").mockResolvedValue(receipt);
  render(<RetainedTransactionFreshness runId="run" requestSha="request" snapshotId="original" canonicalSha="source-sha"/>);
  expect(lookup).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Check saved result freshness"}));
  expect(await screen.findByText(/Earlier source/)).toBeVisible();
  expect(screen.getByText(/Original source: original/)).toBeVisible();
  expect(screen.getByText(/Latest verified source: latest/)).toBeVisible();
  expect(screen.getByText("Original matched coverage: Complete.")).toBeVisible();
  expect(screen.getByText("Original achieved precision: Evidence unavailable.")).toBeVisible();
});

it("rejects a freshness response for a substituted run",async()=>{
  vi.spyOn(api,"transactionFreshness").mockResolvedValue({...receipt,run_id:"other"});
  render(<RetainedTransactionFreshness runId="run" requestSha="request" snapshotId="original" canonicalSha="source-sha"/>);
  fireEvent.click(screen.getByRole("button",{name:"Check saved result freshness"}));
  expect(await screen.findByText(/does not match this retained evidence/)).toBeVisible();
  expect(screen.queryByText(/Latest verified source/)).not.toBeInTheDocument();
});
