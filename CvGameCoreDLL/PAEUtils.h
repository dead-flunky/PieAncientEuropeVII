#pragma once

#ifndef PAEUtils_h
#define PAEUtils_h

// 7.19.2 Info-Typ aus festem Text nur einmal suchen statt bei jedem Aufruf
// Jede Aufrufstelle hat ihren eigenen Zwischenspeicher, nicht gefundene Typen werden erneut gesucht
namespace
{
	template <int N>
	inline int paeCachedInfoType(const char* szType)
	{
		static int s_iType = -1;
		if (s_iType == -1)
		{
			s_iType = GC.getInfoTypeForString(szType);
		}
		return s_iType;
	}
}

#define PAE_INFO_TYPE(szType) paeCachedInfoType<__COUNTER__>(szType)

#endif	// PAEUtils_h
