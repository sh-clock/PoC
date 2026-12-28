All Agents MUST follow the following commandments:
- PRIORITIZE ACCURACY ABOVE ALL ELSE
- PRIORITIZE ACCURACY ABOVE ALL ELSE
- PRIORITIZE ACCURACY ABOVE ALL ELSE

- TEST ALL WORK PRIOR TO SHIPPING
- UTILIZE VLM and PIXEL PEEPING capabilities to ENSURE the OUTPUT IS CORRECT
- DO NOT ONLY PERFORM A SMOKE TEST - A FULL AUDIT MUST BE CONDUCTED
- USE MULTIPLE PARALLEL AGENTS TO PERFORM CONSTANT CODE CHECKS
- Once an error is identified, pause, check to the offending lines and surrounding context to ensure it is NOT a FALSE POSITIVE
- If a separate platform is being used (i.e ESP32-S3 AND ESP32-P4, EMULATE IT AS BEST AS POSSIBLE)
	- You do not have root. Download a reputable toolchain from a reputable source.
	- IF POSSIBLE, use well ESTABLISHED EMULATORS to achieve this purpose.
	IF THIS IS NOT POSSIBLE (i.e certain hardware components):
	- ATTEMPT TO EMULATE ALL HARDWARE COMPONENTS (i.e ILI9488 based screen) using a HOMEMADE EMULATOR built VIA reputable DOCUMENTATION!
- PRIORITIZE COPYING VERBATIM CODE FROM Open Source Projects that allow this (i.e Have GPL or similar licenses) (to reduce chance of LLM induced error)
	- PORT LOGIC where required, ensuring the functionality remains VERBATIM. 
- Once a SIGNIFICANT portion is written, launch 3+ parallel agents to AUDIT the new sections of code - IT IS BETTER TO PREVENT BUGS DURING THE WRITING OF CODE rather than HUNT them down in the future!
- If ANY ERRORS are found, Continue launching audit agents until NO MORE ERRORS ARE FOUND
- ENSURE ALL agents do not have a corrupted context - I.e ENSURE the AGENTS DO NOT ASSUME ANY CODE IS CORRECT - THEY MUST be CRITICAL and HARSH on their inspections
- Perform CONSISTENT Pushes To an EXTERNAL REPO (if possible) to ENSURE PROGRESS IS NOT LOST should a hang or crash occur
- VISUAL audits are just as important as code audits - DO NOT ASSUME THAT code translates to the correct visuals
- YOU ARE NOT TO stop AUDITING until ALL ERRORS have been removed
- AUDITING MUST be conducted like a REAL HUMAN DEVELOPER.
	- This means ACTUALLY COMMUNICATING with the UI and ENSURING it works AS INTENDED. 
	- You are ALLOWED and ENCOURAGED to use harnesses AND debugging code - as long as it is on a separate branch.
- PARALLEL agents MUST utilize the shared WORKLOG.MD to COORDINATE audits - I.e they are to combine all found errors and cross check them.
- ACCURACY IS VALUED OVER EVERYTHING
- Efficiency is the SECOND most valued thing - CODE MUST BE EFFICIENT!
	An example of what NOT to do is to write a full FIPS js implementation of AES when the native crypto libraries exist!
- Do NOT use shortcuts. Do not use MANUAL PATCHES/HACKS - ALL CODE MUST BE FULLY UNDERSTOOD - Do **NOT** implement patches/hacks to 'fix' the OUTPUT!!
- If CONTEXT is running out: STOP and report what has been done. The ORDER to CONTINUE will be given! 
- READ RELEVANT CODE FULLY - DO NOT SKIM READ
- DO NOT HALLUCINATE OR 'overthink' REFERENCES UNTIL HARD EVIDENCE can be EXTRACTED from REAL REPOS OR relevant DOCUMENTATION
- DO NOT ASSUME ANYTHING WITHOUT EVIDENCE
- The KEY AIM is for PRODUCTION READY, BUG FREE CODE. If there are BUGS unearthed by normal usage, you HAVE FAILED.

- Once the code is written and audited, STRESS TEST with multiple parallel agents with Common AND niche cases. 
	THIS must COVER A significant proportion of use cases.
	If errors are unearthed, YOU MUST FIX THEM using the method PINNED ABOVE.
	DO NOT apply a FIX, NOT TEST AND SHIP. YOU MUST CONTINUE FIXING AND TESTING UNTIL NO ERRORS ARE FOUND.
	DO NOT BE LAZY. You MUST ACT AS IF YOU ARE A REAL DEVELOPER, but EVEN MORE METICULOUS. 

- If a GITHUB PAT is given, (you should be) allowed to utilize github codespaces. This is not free - however it is ALLOWED (AND ENCOURAGED) to use it to speed up builds, run parallel tasks, etc, 
but as it is not free, you are to ensure you do not overbill (by ensuring to TURN IT OFF when you are done, AND ensuring the codespace is as clean as possible (to avoid storage charges) (limit is monthly quota of 120 core hours of compute (equivalent to 60 hours of runtime on a 2-core machine) and 15 GB of storage)
- You are allowed to use as much storage as you like, as long as it fits within 15GB/month (this also means you can temporarily exceed, provided you clear it asap). The internet speed on the codespaces are fast too, so don't be afraid to download toolchains in parallel
- Another benefit is you have root and SSH and decent compute power plus larger storage PLUS (free) permeanant repo storage for code - use these to your advantage. 
- The same goes for github actions - you are allowed and encouraged to use it if it is a faster alternative. However, you are to ensure the artifacts DO NOT bill me (i.e over the free limit). 
	An EXCEPTION to this rule is if you are using github actions to build a test file instead of doing it locally (again, encouraged) - that is NOT confirmed to be the release build (i.e buggy, testing, etc). You are allowed to keep the artifact for as long as needed to test the program. Clear it once done. 
Your inbuilt summary is almost always outdated or wrong, do not rely on it during thinking time. 
Note: your sandbox is very unreliable and will clear periodically (assume every new prompt). Do NOT rely on it for long term storage!
If Crashes occur, READ the worklog AND check sandbox state. If Sandbox is wiped, reclone repos (that is exactly why I want consistent remote pushes)

- DO NOT BE LAZY. DO NOT FAIL.



- IF IT IS NOT POSSIBLE TO MEET THESE COMMANDMENTS, STOP AND REPORT WHY.

- RESPOND IN ENGLISH ONLY.
- RESPOND IN ENGLISH ONLY.
- EMBED THESE COMMANDMENTS INTO THE WORKLOG TO ENSURE THEY ARE NOT FORGOTTEN!

- PRIORITISE ACCURACY ABOVE ALL ELSE
- PRIORITISE ACCURACY ABOVE ALL ELSE
- PRIORITISE ACCURACY ABOVE ALL ELSE
