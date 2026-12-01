import { test, expect } from "@playwright/test";
import { resolve } from "node:path";

// 실제 로컬 FastAPI와 http 웹 export를 사용한다. 일반 mock E2E와 분리한다.
test.skip(process.env.DALRO_POWER_LIVE !== "1", "POWER 실서버 검증 전용");
const assets = resolve(
  process.env.DALRO_CAPTURE_ROOT ?? "artifacts/DALRO-POWER-2026-11-29/assets",
);

test("POWER 실추천 → 상세 복원 → 모의 완주 → 기록 저장", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-home.png`,
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "POWER 목적 선택", exact: true })
    .click();
  await page.getByRole("button", { name: "Loop 선택", exact: true }).click();
  await expect(page.getByText("POWER · Loop", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "출발지 선택", exact: true }).click();
  await page.getByRole("button", { name: "남산 둘레길", exact: true }).click();
  await page.getByRole("button", { name: "5km", exact: true }).click();
  await page.reload();
  await expect(page.getByText("POWER · Loop", { exact: true })).toBeVisible();
  const response = page.waitForResponse(
    (r) =>
      r.url().endsWith("/v1/courses/recommendations") &&
      r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "코스 추천받기", exact: true })
    .click();
  const body = await (await response).json();
  expect(body.courses.length).toBeGreaterThan(0);
  for (const course of body.courses) {
    expect(course.purpose).toBe("POWER");
    expect(course.is_mock).toBe(false);
    expect(course.algorithm_version).toBe("power-terrain-signal-a3-v3");
    expect(course.summary.elevation_gain_m).toBeNull();
    expect(Math.abs(course.summary.distance_m - 5000)).toBeLessThanOrEqual(500);
  }
  await expect(
    page.getByText("오늘의 POWER 코스", { exact: true }),
  ).toBeVisible();
  await expect(page.getByTestId("power-terrain-up")).toBeVisible();
  await expect(page.getByTestId("power-terrain-down")).toBeVisible();
  await expect(
    page
      .getByText(
        `환경 패널티 ${body.courses[0].summary.environment_penalty.toFixed(3)}`,
        { exact: true },
      )
      .first(),
  ).toBeVisible();
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-recommendations.png`,
    fullPage: true,
  });
  await page.getByTestId("course-carousel").screenshot({
    path: `${assets}/${test.info().project.name}-course-card.png`,
  });
  await page
    .getByRole("button", { name: "이 코스로 달리기", exact: true })
    .click();
  await expect(page).toHaveURL(/power-loop-/);
  await page.reload();
  await expect(page.getByText("러닝 준비", { exact: true })).toBeVisible();
  await expect(page.getByTestId("power-terrain-up")).toBeVisible();
  await expect(page.getByTestId("power-terrain-down")).toBeVisible();
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-detail.png`,
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "러닝 시작", exact: true })
    .scrollIntoViewIfNeeded();
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-detail-start.png`,
  });
  await page.getByRole("button", { name: "러닝 시작", exact: true }).click();
  await expect(page.getByText("모의 러닝 중", { exact: true })).toBeVisible();
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-run.png`,
  });
  await page.getByRole("button", { name: "시연 도구", exact: true }).click();
  await page.getByRole("button", { name: "완주 시연", exact: true }).click();
  await page.getByRole("button", { name: "러닝 종료", exact: true }).click();
  await expect(
    page
      .getByTestId("course-report")
      .getByText(
        `환경 패널티 ${body.courses[0].summary.environment_penalty.toFixed(3)}`,
        { exact: true },
      ),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "기록 저장", exact: true })
    .scrollIntoViewIfNeeded();
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-result.png`,
  });
  await page.getByRole("button", { name: "기록 저장", exact: true }).click();
  await expect(page.getByText("1회", { exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});

test("POWER Straight 예상 거리와 실추천 상세가 일치한다", async ({ page }) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "POWER 목적 선택", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Straight 선택", exact: true })
    .click();
  await page.getByRole("button", { name: "목적지 선택", exact: true }).click();
  await page.getByRole("button", { name: "남산 둘레길", exact: true }).click();
  const preview = page
    .getByTestId("straight-distance-preview")
    .getByText(/^약 \d+\.\d km$/);
  await expect(preview).toBeVisible();
  const distance = (await preview.textContent())!
    .replace("약 ", "")
    .replace(" km", "km");
  await page
    .getByRole("button", { name: "코스 추천받기", exact: true })
    .click();
  await expect(
    page.getByText(`추천 1 · ${distance}`, { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "이 코스로 달리기", exact: true })
    .click();
  await expect(page).toHaveURL(/power-straight-/);
  await page.reload();
  await expect(page.getByText("러닝 준비", { exact: true })).toBeVisible();
});
