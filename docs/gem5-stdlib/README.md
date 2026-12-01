# اجرای مثال‌ها با کتابخانهٔ استاندارد gem5

این بسته پیکربندی‌های Python، سورس C بنچمارک‌ها و اسکریپت‌های اجرای Hello و آزمایش کش را در اختیار شما می‌گذارد. برای اجرای مثال‌ها به یک ساخت gem5 با پشتیبانی RISC-V روی لینوکس یا WSL2 نیاز دارید. نسخهٔ مرجع درس‌ها `v26.0.0.0` است. این پیکربندی‌ها را با فایل اجرایی `gem5.opt` اجرا کنید تا ماژول‌های `m5` و `gem5.components` در دسترس باشند.

## اولین اجرا

از ریشهٔ مخزن یا پوشهٔ استخراج‌شدهٔ `gem5-stdlib-examples` شروع کنید. مسیر زیر را به درخت سورس و ساخت gem5 خودتان تغییر دهید. نمونه از برنامهٔ Hello همراه همان سورس استفاده می‌کند.

```bash
export GEM5_ROOT=/path/to/gem5
export GEM5_BIN="$GEM5_ROOT/build/RISCV/gem5.opt"
"$GEM5_BIN" --outdir=results/hello configs/basic/hello.py \
    --isa riscv --binary "$GEM5_ROOT/tests/test-progs/hello/bin/riscv/linux/hello"
```

خروجی برنامه شامل `Hello world!` و `code=0` است. آمار در `results/hello/stats.txt` ذخیره می‌شود. برای امتحان برنامهٔ خودتان مسیر یک ELF ایستای RISC-V را به `--binary` بدهید.

## مقایسهٔ دو اندازهٔ کش

اسکریپت ساخت به کامپایلر `riscv64-linux-gnu-gcc` با پشتیبانی از پیوند ایستا نیاز دارد. در Ubuntu بستهٔ `gcc-riscv64-linux-gnu` و کتابخانه‌های توسعهٔ `libc6-dev-riscv64-cross` آن را فراهم می‌کنند. با همان `GEM5_BIN` که بالا تنظیم کردید اجرا کنید.

```bash
bash scripts/build_benchmark.sh riscv64
WORKING_SET_MIB=1 WORKING_SET_PASSES=1 bash scripts/run_cache_validation.sh RISCV 16KiB
WORKING_SET_MIB=1 WORKING_SET_PASSES=1 bash scripts/run_cache_validation.sh RISCV 32KiB
```

هر اجرا زیر `results/` پوشهٔ جداگانه دارد. مقدار `simSeconds` و خطاهای L1D را در `stats.txt` دو اجرا مقایسه کنید. مدل پردازنده، کش و حافظه در `configs/basic/cache_validation.py` و بار کاری در `benchmarks/source/memory_bench.c` تعریف شده‌اند. مثال‌های MSHR و چند‌هسته‌ای نیز در `configs/basic/` قرار دارند.
