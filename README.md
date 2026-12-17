# 404branding
AI-powered branding system by 404 AI Studio. Root before content. Human direction, intelligent execution.

این مخزن برای اجرای پروژهٔ برند استودیو با Codex و نگهداری نسخهٔ ۰٫۳ متد تِزاست. مخزن خصوصی پیشنهاد می‌شود.

## شروع در Codex
در ریشهٔ مخزن این پیام را بفرست.

> با $teza-brand از آخرین وضعیت studio/STATUS.md ادامه بده. هر بار یک سؤال بپرس و در پایان هر مرحله گزارش قابل بازبینی بساز و منتظر تأیید من بمان.

## بازبینی
برای هر مرحله یک شاخه و گزارش جدا در studio بساز. تغییرات متد را جدا بررسی کن. نسخهٔ قابل اشتراک گزارش را از templates/stage.txt بساز. برای ادامهٔ کار، تصمیم‌های تأییدشده و سؤال باز را به وضعیت اضافه کن. پوشه‌های نادیده‌گرفته‌شدهٔ Git جای ذخیرهٔ امن یا پشتیبان نیستند.

## آزمون محلی
Python 3.10+ و بستهٔ cryptography لازم‌اند. برای چاپ مستقیم PDF به Playwright و Chromium و فونت فارسی نیاز است. جزئیات در .agents/skills/teza-brand/references/record.md آمده است.

```sh
python -B tests/replay.py .agents/skills/teza-brand
python -B tests/test_v03.py .agents/skills/teza-brand
```
