#pragma once

#ifndef PAEProfile_h
#define PAEProfile_h

// 7.19.2 Zeitmessung je Runde in PAEProfiler.log, 1 nur fuer Mess-DLL
// Zeiten sind inklusive, verschachtelte Messstellen zaehlen doppelt
#define PAE_PROFILE 0

#if PAE_PROFILE

int paeProfileSlot(const char* szName);
int paeProfileLiteralSlot(const char* szPrefix, const char* szLiteral);
int paeProfilePySlot(const char* szFxn);
void paeProfileAdd(int iSlot, __int64 iTicks);
void paeProfileDump(int iGameTurn);
void paeProfileTurnActive(int iPlayer, bool bActive);

class PAEProfileScope
{
public:
	explicit PAEProfileScope(int iSlot) : m_iSlot(iSlot)
	{
		LARGE_INTEGER t;
		QueryPerformanceCounter(&t);
		m_iStart = t.QuadPart;
	}
	~PAEProfileScope()
	{
		LARGE_INTEGER t;
		QueryPerformanceCounter(&t);
		paeProfileAdd(m_iSlot, t.QuadPart - m_iStart);
	}
private:
	int m_iSlot;
	__int64 m_iStart;
};

#define PAE_PROFILE_CAT2(a, b) a##b
#define PAE_PROFILE_CAT(a, b) PAE_PROFILE_CAT2(a, b)
#define PAE_PROFILE_SCOPE(szName) static int PAE_PROFILE_CAT(s_iPAESlot, __LINE__) = paeProfileSlot(szName); PAEProfileScope PAE_PROFILE_CAT(kPAEScope, __LINE__)(PAE_PROFILE_CAT(s_iPAESlot, __LINE__))
#define PAE_PROFILE_SCOPE_DYN(szName) PAEProfileScope PAE_PROFILE_CAT(kPAEScope, __LINE__)(paeProfileSlot(szName))
#define PAE_PROFILE_COUNT(szName) { static int s_iPAECount = paeProfileSlot(szName); paeProfileAdd(s_iPAECount, 0); }

// Python-Aufrufe mit Zeitmessung je Funktionsname
inline bool paePyCall(const char* szModule, const char* szFxn, void* pArgs = NULL)
{
	PAEProfileScope kScope(paeProfilePySlot(szFxn));
	return gDLL->getPythonIFace()->callFunction(szModule, szFxn, pArgs);
}

template <class T>
inline bool paePyCall(const char* szModule, const char* szFxn, void* pArgs, T pResult)
{
	PAEProfileScope kScope(paeProfilePySlot(szFxn));
	return gDLL->getPythonIFace()->callFunction(szModule, szFxn, pArgs, pResult);
}

inline bool paePyCall(const char* szModule, const char* szFxn, void* pArgs, int* pIntList, int* piListSize)
{
	PAEProfileScope kScope(paeProfilePySlot(szFxn));
	return gDLL->getPythonIFace()->callFunction(szModule, szFxn, pArgs, pIntList, piListSize);
}

#define PAE_PYCALL paePyCall

#else

#define PAE_PROFILE_SCOPE(szName)
#define PAE_PROFILE_SCOPE_DYN(szName)
#define PAE_PROFILE_COUNT(szName)
#define PAE_PYCALL gDLL->getPythonIFace()->callFunction

#endif

#endif	// PAEProfile_h
