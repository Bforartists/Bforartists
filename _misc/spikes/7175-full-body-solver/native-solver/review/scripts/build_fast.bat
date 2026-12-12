@echo off
rem Needs: %VCVARS64% = vcvars64.bat of MSVC 2022 (VC\Auxiliary\Build), %BFA_SRC% = the Bforartists source folder (for the bundled Eigen).
call "%VCVARS64%" >nul
cd /d "%~dp0..\cpp"
cl /nologo /std:c++17 /O2 /EHsc /W3 /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /I %BFA_SRC%\lib\windows_x64\eigen\include\eigen3 dump_fast.cpp /Fe:dump_fast.exe /Fo:..\work\dump_fast.obj