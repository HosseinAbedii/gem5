# گزارش وضعیت نصب و راه‌اندازی gem5

**وضعیت ثبت‌شده:** `2026-11-28` (ساعت محلی تهران، `+03:30`). ساخت RISCV تکمیل شده و یک اجرای hello و دو اجرای حافظه/Cache ثبت شده‌اند. اعداد زیر از `config.ini`، `stats.txt` و `run.log` همان اجراها استخراج شده‌اند؛ دو اجرای Cache هم‌زمان بوده‌اند و نتیجه‌گیری مستقل دربارهٔ زمان میزبان از آن‌ها نمی‌شود.

## خلاصهٔ وضعیت

| بخش | وضعیت فعلی |
|---|---|
| checkout سورس | نسخه و commit ثبت شده‌اند؛ checkout upstream در زمان بازبینی تغییر ثبت‌نشده ندارد. |
| پیش‌نیازها | ابزارهای اصلی در محیط حاضرند؛ SCons در `.venv/` و GNU m4 در `.local/` نگهداری می‌شوند. |
| ساخت `gem5.opt` برای RISCV | **کامل شد**؛ SCons در `13:47:05` پایان موفق را ثبت کرد و باینری 954 MiB ساخته شد. |
| اجرای hello | **اجرا شد**؛ اجرای موفق با `Hello world!` و `code=0`؛ تلاش اول به‌علت guard اشتباه اصلاً شبیه‌سازی را شروع نکرد. |
| اجرای حافظه و Cache | **اجرا شد**؛ دو پیکربندی L1D با 16 KiB و 32 KiB با `code=0` خاتمه یافتند. |
| PDF | تولید شد؛ هر ۱۴ صفحه و هفت نمودار آن پس از رندر با Poppler بازبینی شدند. |
| DOCX | تولید شد. هر ۱۲ صفحهٔ [نسخهٔ Word](Gem5_Installation_Guide_FA.docx)، شامل ۶ جدول و ۷ نمودار، از روی خروجی چاپ Microsoft Word بازبینی شدند. |

## سورس و نسخه

مخزن رسمی در `gem5/` قرار دارد. بررسی محلی گزارش می‌کند:

- tag: `v26.0.0.0`
- commit: `fed0e07e930fecf1e73dce94dd44e69a5bf70c46`
- checkout در وضعیت detached HEAD است؛ `git status --short` در مخزن upstream خروجی نداشت.

این نسخه با [انتشار رسمی gem5 v26.0.0.0](https://github.com/gem5/gem5/releases/tag/v26.0.0.0) تطبیق دارد. دریافت سورس نیز در [`source_download.log`](../logs/source_download.log) ثبت شده است.

## محیط و وابستگی‌ها

مشخصات از گزارش محیط مورخ `2026-11-28` و وضعیت فعلی فایل‌های محلی گرفته شده‌اند؛ جزئیات کامل‌تر در [مشخصات محیط](Environment_Specifications.md) و [`environment_check.log`](../logs/environment_check.log) آمده است.

| جزء | مقدار مشاهده‌شده |
|---|---|
| سیستم‌عامل | Ubuntu 24.04.4 LTS در WSL2 |
| کرنل و معماری میزبان | Linux `6.6.87.2-microsoft-standard-WSL2`، `aarch64` |
| منابع زمان بررسی | ۸ CPU منطقی، ۷٫۵ GiB RAM، ۱۱ GiB swap |
| کامپایلر | GNU g++ 13.3.0 |
| Python و headerها | Python 3.12.3، `Python.h` در `/usr/include/python3.12` |
| SCons | 4.11.1 در `.venv/lib/python3.12/site-packages/` |
| GNU m4 | 1.4.19 در `.local/root/usr/bin/m4` |
| موارد دیگر | GNU Make 4.3، Git 2.43.0، `zlib1g-dev` برای arm64 |

در این پروژه `RISCV` نام build target و ISA workload است؛ معماری میزبان گزارش‌شده `aarch64` است. SCons و m4 محلی‌اند تا فرمان ساخت از مسیرهای داخل پروژه استفاده کند. `protoc` در دسترس نبود؛ در log فعلی این مورد به پشتیبانی optional از protobuf tracing مربوط است. در تلاش build همچنین نبود tcmalloc، libpng، HDF5 و Capstone به‌صورت هشدار/غیرفعال‌شدن قابلیت‌های اختیاری گزارش شده است.

`environment_check.log` یک snapshot پیش از پایان ساخت است؛ خط آن مبنی بر نبود باینری RISCV به همان زمان بررسی اولیه مربوط است و وضعیت بعدی را توصیف نمی‌کند.

## ثبت ساخت

سوابق زیر از [`gem5_build.log`](../logs/gem5_build.log) و یادداشت عملیات جاری گرفته شده‌اند:

1. ساخت با هدف `RISCV` و دو job در `12:22:25 +03:30` شروع شد.
2. در `12:41:53` اجرای نخست عمداً متوقف شد و ادامهٔ افزایشی با سه job آغاز شد.
3. در حدود `13:34`، هنگام تولید فایل‌های RISCV، پایش عملیات حدود `7 GiB` مصرف RAM و `233 MiB` مصرف swap با سه job فعال ثبت کرد. log یک invocation با دو job در `13:34:14` را نیز ثبت می‌کند.
4. برای کاهش فشار حافظه، ادامه از `13:34:38` عمداً با یک job اجرا شد.
5. SCons در `13:47:05 +03:30` پیام `done building targets` را ثبت کرد. باینری `gem5/build/RISCV/gem5.opt` موجود و executable است؛ اندازهٔ نمایش‌داده‌شده `954 MiB` و معماری ELF میزبان `aarch64` است.
6. بازهٔ دیواری از شروع نخست (`12:22:25`) تا پایان موفق (`13:47:05`) برابر `1:24:40` است. این بازه توقف دستی، ازسرگیری‌ها و تغییر تعداد jobها را شامل می‌شود و زمان خالص کامپایل نیست.
7. بررسی افزایشی با فرمان `GEM5_JOBS=1 ./scripts/build_gem5.sh` از `13:49:55` تا `13:50:04` انجام شد؛ SCons گفت هدف up-to-date است و اجرا با کد خروج `0` تمام شد. این اجرا تأیید incremental است، نه build مجدد.

**نتیجهٔ ساخت: کامل شد.** فرمان عمومی پروژه `./scripts/build_gem5.sh` است؛ `GEM5_TARGET` و `GEM5_JOBS` آن را تنظیم می‌کنند. لاگ‌های مرتبط: [`gem5_build.log`](../logs/gem5_build.log) و [`incremental_build_check.log`](../logs/incremental_build_check.log).

هشدارهای ساخت شامل نبود tcmalloc (پیام SCons دربارهٔ بهبود بالقوهٔ 12٪، نه اندازه‌گیری این پروژه)، libpng (غیرفعال‌شدن PNG framebuffer)، HDF5، Capstone و `protoc` (غیرفعال‌شدن پشتیبانی protobuf tracing) بود. هشدار معماری SystemC نیز ثبت شد. این موارد در summary به‌عنوان قابلیت‌های اختیاری آمده‌اند؛ باینری در ادامه ساخته شد.

## شبیه‌سازی‌ها و نتایج

### اجرای hello RISC-V

تلاش نخست `results/hello-RISCV-d3quDw/` فایل `stats.txt` صفر‌بایتی داشت و `run.log` آن پیش از ورود به شبیه‌سازی پایان یافت. علت این بود که پیکربندی فقط guard مربوط به `__main__` را داشت، در حالی که gem5 اسکریپت را با نام `__m5_main__` اجرا می‌کند. guard اصلاح شد تا هر دو مقدار پذیرفته شوند. اجرای موفق در [`hello-RISCV-dvGWNd/run.log`](../results/hello-RISCV-dvGWNd/run.log) پیام `Hello world!` چاپ کرد و با `code=0` خارج شد.

فرمان دقیق ثبت‌شده:

```bash
/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/hello-RISCV-dvGWNd \
  /home/abedi/payan-name/gem5/configs/basic/hello.py --isa riscv
```

از `stats.txt`: `simTicks=517168000`، `simSeconds=0.000517` و `simInsts=6902`. فایل پیکربندی و آمار در [`config.ini`](../results/hello-RISCV-dvGWNd/config.ini) و [`stats.txt`](../results/hello-RISCV-dvGWNd/stats.txt) هستند.

### آزمایش حافظه و Cache

دو اجرا با `TimingSimpleCPU` در 1 GHz، L1I برابر 32 KiB، L2 مشترک 256 KiB، DDR3-1600 با address range برابر 256 MiB، working set برابر 2 MiB و سه گذر خواندن انجام شدند. اندازهٔ L1D تنها پارامتر مقایسه‌شده در دو command ثبت‌شده بود:

```bash
/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/cache-validation-RISCV-l1d16-sICZCP \
  /home/abedi/payan-name/gem5/configs/basic/cache_validation.py \
  --isa riscv --binary /home/abedi/payan-name/gem5/benchmarks/binaries/riscv64/memory_bench \
  --mib 2 --passes 3 --l1d-size 16KiB

/home/abedi/payan-name/gem5/gem5/build/RISCV/gem5.opt \
  --outdir=/home/abedi/payan-name/gem5/results/cache-validation-RISCV-l1d32-cioSNK \
  /home/abedi/payan-name/gem5/configs/basic/cache_validation.py \
  --isa riscv --binary /home/abedi/payan-name/gem5/benchmarks/binaries/riscv64/memory_bench \
  --mib 2 --passes 3 --l1d-size 32KiB
```

هر دو run با `code=0` خاتمه یافتند و برنامه checksum یکسان `13020460092472557568` چاپ کرد. شاخص‌های خوانده‌شده از فایل‌های `stats.txt`:

| L1D | دسترسی‌های demand | missهای demand | نرخ miss | چرخه‌های CPU | IPC | simInsts | simSeconds |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 KiB | 1,075,122 | 2,911 | 0.002708 | 6,229,604 | 0.735323 | 4,580,770 | 0.006230 |
| 32 KiB | 1,075,122 | 2,895 | 0.002693 | 6,228,779 | 0.735420 | 4,580,770 | 0.006229 |

برنامه به‌ترتیب `elapsed_ns=5991393` و `elapsed_ns=5990789` چاپ کرد. هر دو run در `13:48:44` آغاز شدند و هم‌زمان اجرا شدند؛ `hostSeconds=3.31` و `3.29` هم‌پوشان‌اند و معیار مقایسهٔ مستقل زمان میزبان نیستند. با یک اجرا برای هر پیکربندی، اختلاف‌های جدول فقط مشاهدات این workload هستند و برتری عمومی یک اندازهٔ cache را ثابت نمی‌کنند. `config.ini` نشان می‌دهد `StridePrefetcher` با مقدارهای پیکربندی پیش‌فرض، از جمله degree 4، فعال بوده است؛ کنترل بدون prefetch اجرا نشده است.

### هشدارهای زمان اجرا

در runهای کامل، logها این موارد را گزارش می‌کنند:

- ظرفیت دستگاه DRAM برابر `8192 Mbytes` در برابر address range برابر `256 Mbytes`؛ این عدم تطابق باید در تفسیر/گسترش آزمایش حافظه لحاظ یا اصلاح شود.
- مدل RISC-V پروفایل `RVA23S64` هشدار می‌دهد که تعدادی extension اجباری را در این build پیاده‌سازی/گزارش نمی‌کند.
- pydot در دسترس نیست، بنابراین فایل dot تولید نشده است؛ یک هشدار دربارهٔ legacy stat نیز دیده می‌شود.
- سوکت‌های remote GDB غیرفعال‌اند. در SE logهای `set_robust_list` و `mprotect` را نادیده‌گرفته‌شده گزارش کردند؛ `readlink` هم هشدار رفتار بالقوهٔ وابسته به محیط داد.

این هشدارها در `run.log`ها ثبت شده‌اند؛ پایان با `code=0` برای runهای یادشده هم‌زمان با وجود هشدارهاست. هیچ توان/انرژی محاسبه یا ادعای فیزیکی گزارش نشده است.

## محدودیت‌های راستی‌آزمایی

- نتایج Cache فقط شامل یک اجرای هر اندازهٔ L1D است و دو اجرا با هم هم‌زمان شدند؛ `hostSeconds` و زمان دیواری این‌ها را benchmark مستقل نمی‌کند.
- هشدار عدم تطابق ظرفیت DRAM (8192 Mbytes در برابر 256 Mbytes address range) در runها وجود دارد؛ برای تحلیل ظرفیت واقعی/توان DRAM باید پیکربندی تطبیق داده شود.
- prefetcher از نوع `StridePrefetcher` فعال است و اجرای کنترل بدون آن نداریم.
- `protoc` نصب نیست و protobuf tracing در این محیط ساخته نشده است. نبود libpng، HDF5 و Capstone قابلیت‌های اختیاری مرتبط را غیرفعال کرده است؛ tcmalloc نیز نصب نیست.
- PDF از راهنمای Markdown با مرورگر Edge و نمودارهای Mermaid تولید شد؛ هر ۱۴ صفحه با Poppler به تصویر تبدیل و از نظر خوانایی بررسی شدند. چند مسیر طولانی در نمودارهای عمودی شکسته می‌شوند، ولی خوانا هستند.
- نسخهٔ DOCX از همان راهنما ساخته شد. در خروجی چاپ Microsoft Word، جهت و هم‌ترازی متن فارسی، جهت دستورهای ترمینال، شماره‌های فهرست، جدول‌ها و برچسب‌های نمودارها بررسی شدند. متن و جدول‌ها قابل ویرایش‌اند و نمودارها به‌صورت تصویر در سند قرار دارند.

## منابع وضعیت

- [لاگ دریافت سورس](../logs/source_download.log)
- [لاگ نصب وابستگی‌ها](../logs/dependency_installation.log)
- [لاگ بررسی محیط](../logs/environment_check.log)
- [لاگ ساخت gem5](../logs/gem5_build.log)
- [لاگ بررسی incremental build](../logs/incremental_build_check.log)
- [لاگ اجرای hello](../logs/hello_world_simulation.log)
- [لاگ تجمیعی دو اجرای Cache](../logs/memory_test.log)
- [لاگ اجرای L1D=16 KiB](../logs/memory_test_16KiB.log)
- [لاگ اجرای L1D=32 KiB](../logs/memory_test_32KiB.log)
- [آمار hello](../results/hello-RISCV-dvGWNd/stats.txt) و [پیکربندی hello](../results/hello-RISCV-dvGWNd/config.ini)
- آمار Cache: [L1D=16 KiB](../results/cache-validation-RISCV-l1d16-sICZCP/stats.txt) و [L1D=32 KiB](../results/cache-validation-RISCV-l1d32-cioSNK/stats.txt)
- پیکربندی Cache: [L1D=16 KiB](../results/cache-validation-RISCV-l1d16-sICZCP/config.ini) و [L1D=32 KiB](../results/cache-validation-RISCV-l1d32-cioSNK/config.ini)
- [راهنمای نصب و شروع کار](Gem5_Installation_Guide_FA.md)
- [نقشهٔ منبع فارسی](source_map_FA.md)
- [راهنمای رسمی ساخت gem5](https://www.gem5.org/documentation/general_docs/building)
- [انتشار رسمی v26.0.0.0](https://github.com/gem5/gem5/releases/tag/v26.0.0.0)
