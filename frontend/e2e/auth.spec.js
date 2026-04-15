import { test, expect } from '@playwright/test';

test.describe('Авторизация', () => {
  test('4.1. Успешный вход и выход', async ({ page }) => {
    await page.goto('http://localhost:3000/login');
    
    await page.fill('input[placeholder*="логин"]', 'admin');
    await page.fill('input[placeholder*="пароль"]', 'admin123');
    await page.click('button[type="submit"]');
    
    await expect(page).toHaveURL('http://localhost:3000/');
    
    await expect(page.getByRole('heading', { name: 'Баланс' })).toBeVisible();
    
    await page.getByRole('button', { name: 'Обновить баланс' }).click();

    await page.waitForTimeout(1000); 
    
    await page.click('button:has-text("Выйти")');
    await expect(page).toHaveURL('http://localhost:3000/login');
  });

  test('4.2. Создание транзакции', async ({ page }) => {
  });

  test('4.3. Фильтрация транзакций', async ({ page }) => {
  });
});