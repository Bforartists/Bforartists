@echo off
rem Needs: %VCVARS64% = vcvars64.bat of MSVC 2022 (VC\Auxiliary\Build), %BFA_SRC% = the Bforartists source folder (for the bundled Eigen).
rem REVIEW build: the builder's replay.cpp (same flags as scripts\build_cpp.bat) and the review's dump.cpp, into review\cpp. Log: review\work\logs\build.log
call "%VCVARS64%" >nul
cd /d "%~dp0..\cpp"
set EIG=%BFA_SRC%\lib\windows_x64\eigen\include\eigen3
cl /nologo /std:c++17 /O2 /EHsc /W3 /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /I %EIG% replay.cpp /Fe:replay_rv.exe /Fo:..\work\replay_rv.obj
cl /nologo /std:c++17 /O2 /EHsc /W3 /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /I %EIG% dump.cpp /Fe:dump.exe /Fo:..\work\dump.obj
cl /nologo /std:c++17 /O2 /EHsc /W3 /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /I %EIG% /arch:AVX2 dump.cpp /Fe:dump_avx2.exe /Fo:..\work\dump_avx2.obj
