import { expect, test, type Page } from "@playwright/test";

const password = process.env.DEMO_PASSWORD ?? "demo-pass-12345";

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("**/app");
}

test("a risk in the video becomes an incident, and only an officer closes it", async ({
  page,
  browser,
}) => {
  await signIn(page, "supervisor@example.com");
  await page.goto("/app/watch");
  await page.getByRole("button", { name: "Play the example video" }).click();
  await expect(page.getByText(/^1 person, 1 forklift$/)).toBeVisible({
    timeout: 15_000,
  });
  const incident = page
    .getByRole("link", { name: /away from a forklift/ })
    .first();
  await expect(incident).toBeVisible({ timeout: 20_000 });
  await incident.click();
  await page.waitForURL("**/incidents/*");
  await page.getByLabel("Action").fill("Asked the driver to wait at the door.");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(
    page.getByText("A safety officer checks the action"),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Close the incident" }),
  ).toHaveCount(0);

  const officer = await browser.newPage();
  await signIn(officer, "officer@example.com");
  await officer.goto(new URL(page.url()).pathname);
  await officer.getByRole("button", { name: "Close the incident" }).click();
  await expect(
    officer.getByText("Asked the driver to wait at the door."),
  ).toBeVisible();
  await expect(officer.getByLabel("Action")).toHaveCount(0);
});

test("an officer adds a camera and watches live", async ({ page }) => {
  await signIn(page, "officer@example.com");
  await page.goto("/app/cameras");
  const name = `Gate ${Date.now()}`;
  await page.getByRole("button", { name: "New camera" }).click();
  await page.getByLabel("Name of the place").fill(name);
  await page
    .getByRole("button", { name: /^(Add|Save)/ })
    .last()
    .click();
  await expect(page.getByText(name).first()).toBeVisible();
  await page.goto("/app/watch");
  await page.getByLabel("Rules of the camera").selectOption({ label: name });
  await page.getByRole("button", { name: "Use this camera" }).click();
  // The test browser has a camera that shows a green picture without people
  await expect(page.getByText(/^\d+ ms$/)).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("0 people, 0 forklifts")).toBeVisible();
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(
    page.getByRole("button", { name: "Use this camera" }),
  ).toBeVisible();
});

async function addCamera(page: Page, name: string) {
  await signIn(page, "officer@example.com");
  await page.goto("/app/cameras");
  await page.getByRole("button", { name: "New camera" }).click();
  await page.getByLabel("Name of the place").fill(name);
  await page.getByRole("button", { name: "Add camera" }).click();
  // The app opens the page of the new camera by itself
  await expect(page.getByRole("heading", { name })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Rules" })).toBeVisible();
}

test("an officer measures the floor of a camera", async ({ page }) => {
  await addCamera(page, `Hall ${Date.now()}`);
  const picker = page.getByLabel(/Set the four corners/);
  const box = (await picker.boundingBox())!;
  for (const [x, y] of [
    [0.3, 0.9],
    [0.7, 0.9],
    [0.6, 0.6],
    [0.4, 0.6],
  ])
    await picker.click({ position: { x: x * box.width, y: y * box.height } });
  await page.getByLabel("Width in metres").fill("4");
  await page.getByLabel("Length away from the camera").fill("6");
  await page.getByRole("button", { name: "Use this floor" }).click();
  await page.getByLabel(/Highest speed of a forklift/).fill("8");
  await page.getByRole("button", { name: "Save rules" }).click();
  await expect(page.getByText("Rules saved")).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("img", { name: "Measured floor, 4 x 6 metres" }),
  ).toBeVisible();
});

// Needs a network camera: docker compose --profile camera up -d
test("the server watches a network camera alone", async ({ page }) => {
  test.skip(!process.env.CAMERA_ADDRESS, "CAMERA_ADDRESS is not set");
  await addCamera(page, `Dock ${Date.now()}`);
  await page
    .getByLabel("Address of a network camera")
    .fill(process.env.CAMERA_ADDRESS!);
  await page.getByRole("button", { name: "Save rules" }).click();
  await expect(page.getByText("Watched by the server")).toBeVisible({
    timeout: 40_000,
  });
  await expect(
    page.getByAltText("Newest picture of the camera, faces are hidden"),
  ).toBeVisible();
  // The incident comes from the thread of the server, nobody presses "Watch"
  await expect(page.getByText(/The last \d+ incidents?/)).toBeVisible({
    timeout: 60_000,
  });
});
