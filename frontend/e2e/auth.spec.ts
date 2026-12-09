import { expect, test } from '@playwright/test'

const unique = () => `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`

test('wrong credentials are refused with a reason', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(unique())
  await page.getByLabel('Password').fill('not-the-password')
  await page.locator('form button[type="submit"]').click()
  await expect(page.locator('form').getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})

test('a new account can be created and is signed in', async ({ page }) => {
  const email = unique()
  await page.goto('/login')
  await page.getByRole('tab', { name: 'Create account' }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(`e2e-${Math.random().toString(36).slice(2, 12)}`)
  await page.locator('form button[type="submit"]').click()
  await expect(page.getByText(`Account created for ${email}`)).toBeVisible()
  await expect(page).not.toHaveURL(/\/login/)
})

test('Models is Group-only: not offered to visitors, and a market copy sends you to Global', async ({ page }) => {
  await page.goto('/global/overview')
  await expect(page.getByRole('link', { name: 'Portfolio' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Models', exact: true })).toHaveCount(0)

  await page.goto('/us/models')
  await expect(page).toHaveURL(/\/global\/models$/)
  await expect(page.getByText(/restricted to the Group/)).toBeVisible()
})
