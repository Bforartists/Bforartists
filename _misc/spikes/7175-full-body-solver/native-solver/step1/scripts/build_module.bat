@echo off
rem SPDX-FileCopyrightText: 2026 Bforartists Authors
rem
rem SPDX-License-Identifier: GPL-2.0-or-later
rem Builds puppet_native.pyd for Bforartists' Python 3.13 with MSVC 2022 (/O2 /std:c++17). Output: step1\build\<variant>\puppet_native.pyd (the file name must stay puppet_native.pyd).
rem usage: build_module.bat [default|avx2|lu|lu_avx2|checked]   (default = tuned linear solve LDLT + symmetric product, plain SSE2 x64; avx2 = /arch:AVX2; lu = plain partial pivot LU build to compare;
rem        checked = Eigen asserts and MSVC runtime checks ON, for the robustness fuzz only)
setlocal
set V=%1
if "%V%"=="" set V=default
if "%VCVARS64%"=="" (echo set VCVARS64 to the full path of vcvars64.bat & exit /b 1)
if "%BFA_SRC%"=="" (echo set BFA_SRC to the Bforartists source folder & exit /b 1)
call "%VCVARS64%" >nul
set ROOT=%~dp0..
set PY=%BFA_SRC%\lib\windows_x64\python\313
set EIG=%BFA_SRC%\lib\windows_x64\eigen\include\eigen3
set OUT=%ROOT%\build\%V%
set OBJ=%ROOT%\work\obj\%V%
if not exist %OUT% mkdir %OUT%
if not exist %OBJ% mkdir %OBJ%
set FLAGS=/nologo /std:c++17 /O2 /EHsc /W3 /LD /DNDEBUG /DEIGEN_DONT_PARALLELIZE
set DEFS=/DPUPPET_NATIVE_BUILD=\"%V%\"
if "%V%"=="avx2" set FLAGS=%FLAGS% /arch:AVX2
if "%V%"=="lu" set DEFS=%DEFS% /DPUPPET_LU=1
if "%V%"=="lu_avx2" set DEFS=%DEFS% /DPUPPET_LU=1
if "%V%"=="lu_avx2" set FLAGS=%FLAGS% /arch:AVX2
if "%V%"=="checked" set FLAGS=/nologo /std:c++17 /O2 /EHsc /W3 /LD /DEIGEN_DONT_PARALLELIZE
cl %FLAGS% %DEFS% /I %PY%\include /I %EIG% /I %ROOT%\src %ROOT%\src\puppet_native.cpp /Fo%OBJ%\ /Fe%OUT%\puppet_native.pyd /link /LIBPATH:%PY%\libs /INCREMENTAL:NO
exit /b %ERRORLEVEL%
