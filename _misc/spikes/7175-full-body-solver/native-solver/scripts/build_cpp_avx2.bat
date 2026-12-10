@echo off
rem Needs: %VCVARS64% = vcvars64.bat of MSVC 2022 (VC\Auxiliary\Build), %BFA_SRC% = the Bforartists source folder (for the bundled Eigen).
rem builds cpp\replay.exe with MSVC /O2 (Visual Studio 2022). Log: work\logs\build_cpp.log
call "%VCVARS64%" >nul
cd /d "%~dp0..\cpp"
cl /nologo /std:c++17 /O2 /EHsc /W3 /DNDEBUG /I %BFA_SRC%\lib\windows_x64\eigen\include\eigen3 replay.cpp /arch:AVX2 /Fe:replay_avx2.exe /Fo:..\work\replay_avx2.obj
