import { expect, type APIRequestContext, test } from "@playwright/test";

const post = async (
  request: APIRequestContext,
  path: string,
  data?: object,
) => {
  const response = await request.post(`/api${path}`, { data });
  expect(response.ok()).toBe(true);
};

test("the queue shows every claim", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(25);
});

test("steps appear on the claim page as the agent works", async ({
  page,
  request,
}) => {
  await page.goto("/#/claims/CLM-1004");
  await expect(page.getByText("No steps yet.")).toBeVisible();

  await post(request, "/claims/CLM-1004/start");
  await post(request, "/claims/CLM-1004/steps", {
    text: "Read claim CLM-1004",
  });
  await expect(page.getByText("Read claim CLM-1004")).toBeVisible();
  await expect(
    page.getByText("The agent is working on this claim."),
  ).toBeVisible();

  await post(request, "/claims/CLM-1004/steps", {
    text: "Read the policy wording",
  });
  await expect(page.getByText("Read the policy wording")).toBeVisible();
});

test("a handler signs off a payout over $1,000", async ({ page, request }) => {
  await post(request, "/claims/CLM-1003/start");
  await post(request, "/claims/CLM-1003/decision", {
    decision: "approve",
    payout: 3800,
    reason: "The trip was canceled for a covered reason.",
    policy_section: "2. Trip Cancellation",
  });

  await page.goto("/");
  const row = page.getByRole("row").filter({ hasText: "CLM-1003" });
  await expect(row.getByText("Waiting for sign-off")).toBeVisible();
  await row.getByRole("link", { name: "CLM-1003" }).click();

  await page.getByRole("combobox", { name: "Handler" }).selectOption({
    label: "Dana Whitfield",
  });
  await page.getByRole("button", { name: "Sign off" }).click();

  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Decided",
  );
  await expect(page.getByText("Signed off by")).toBeVisible();
  await expect(page.getByText("Dana Whitfield")).toBeVisible();
  await expect(page.getByText("Paid", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign off" })).toBeHidden();
});

test("a declined claim shows its reasons and no sign-off", async ({
  page,
  request,
}) => {
  await post(request, "/claims/CLM-1005/start");
  await post(request, "/claims/CLM-1005/decision", {
    decision: "decline",
    payout: 0,
    reason: "The loss happened before the policy started.",
    policy_section: "8. General Exclusions",
  });

  await page.goto("/#/claims/CLM-1005");
  await expect(page.getByText("Declined")).toBeVisible();
  await expect(
    page.getByText("The loss happened before the policy started."),
  ).toBeVisible();
  await expect(page.getByText("8. General Exclusions")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign off" })).toBeHidden();
});
