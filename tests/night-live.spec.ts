import { test, expect } from "@playwright/test";
import { resolve } from "node:path";

// 실제 로컬 FastAPI와 http 웹 export를 사용한다. 일반 mock E2E와 분리한다.
test.skip(process.env.DALRO_NIGHT_LIVE !== "1", "NIGHT 실서버 검증 전용");
const assets = resolve(
  process.env.DALRO_NIGHT_CAPTURE_ROOT ??
    "artifacts/DALRO-NIGHT-2026-11-30/assets",
);

test("NIGHT 실추천 → 상세 복원 → 모의 완주 → 기록 저장", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-home.png`,
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "NIGHT 목적 선택", exact: true })
    .click();
  await page.getByRole("button", { name: "Loop 선택", exact: true }).click();
  await expect(page.getByText("NIGHT · Loop", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "출발지 선택", exact: true }).click();
  await page.getByRole("button", { name: "남산 둘레길", exact: true }).click();
  await page.getByRole("button", { name: "5km", exact: true }).click();
  await page.reload();
  await expect(page.getByText("NIGHT · Loop", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /^(주간|야간)$/ })).toHaveCount(
    0,
  );
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-settings.png`,
    fullPage: true,
  });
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
    expect(course.purpose).toBe("NIGHT");
    expect(course.is_mock).toBe(false);
    expect(course.algorithm_version).toBe("night-lamp20-slope-stop-a3-v4");
    expect(course.summary.elevation_gain_m).toBeNull();
    expect(course.summary.light_proximity_ratio).toBeGreaterThanOrEqual(0);
    expect(course.summary.light_proximity_ratio).toBeLessThanOrEqual(1);
    expect(
      course.reasons.some(
        (r: { code: string; description: string }) =>
          r.code === "lighting" && r.description.includes("실제 밝기"),
      ),
    ).toBe(true);
    expect(Math.abs(course.summary.distance_m - 5000)).toBeLessThanOrEqual(500);
  }
  await expect(
    page.getByText("오늘의 NIGHT 코스", { exact: true }),
  ).toBeVisible();
  // 고정 용산구 seed의 남산 5km 예시는 서울시 가로등만 쓰면 52곳이다.
  expect(body.courses[0].streetlight_positions.length).toBeGreaterThan(52);
  await expect(
    page.getByText("가로등·보안등 근접 구간", { exact: true }),
  ).toBeVisible();
  const lighting = page.getByTestId("night-lighting-path");
  await expect(lighting).toBeVisible();
  await expect(lighting).toHaveAttribute("d", /^M.+L/);
  await expect(page.getByTestId("night-streetlights")).toHaveCount(0);
  await expect(
    page.getByText("가로등 근접 조건을 어느 정도 만족해요.", { exact: true }),
  ).toHaveCount(0);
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
  await expect(page).toHaveURL(/night-loop-/);
  await page.reload();
  await expect(page.getByText("러닝 준비", { exact: true })).toBeVisible();
  await expect(lighting).toBeVisible();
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
  await page.screenshot({
    path: `${assets}/${test.info().project.name}-result-full.png`,
    fullPage: true,
  });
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

test("NIGHT Straight 예상 거리와 실추천 상세가 일치한다", async ({ page }) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "NIGHT 목적 선택", exact: true })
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
  await expect(page).toHaveURL(/night-straight-/);
  await page.reload();
  await expect(page.getByText("러닝 준비", { exact: true })).toBeVisible();
});
