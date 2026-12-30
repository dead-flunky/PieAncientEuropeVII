#include "CvGameCoreDLL.h"
#include "CvGameAI.h"
#include "CvPlayerAI.h"
#include "CvTeamAI.h"
#include "CvInfos.h"
#include "CvDLLUtilityIFaceBase.h"
#include <frameobject.h>

// 7.23 KI-Entscheidungsprotokoll, siehe PAEAILog.h

void PAEAILog(const char* szFormat, ...)
{
	static char buf[2048];
	va_list args;
	va_start(args, szFormat);
	_vsnprintf(buf, 2048 - 4, szFormat, args);
	va_end(args);
	buf[2048 - 4] = 0;

	CvString szLine;
	szLine.Format("[T%d] %s", GC.getGameINLINE().getGameTurn(), buf);
	// 7.23 logMsg formatiert erneut, Prozentzeichen verdoppeln
	CvString szOut;
	for (const char* p = szLine.c_str(); *p != 0; p++)
	{
		szOut += *p;
		if (*p == '%')
		{
			szOut += '%';
		}
	}
	gDLL->logMsg("PAE_AI_Decisions.log", szOut.c_str(), false, false);
}

// 7.23 Hauptstadt in Klammern ohne Leerzeichen, damit Spieler gleicher Civ unterscheidbar sind
CvString PAEAILogCapital(PlayerTypes ePlayer)
{
	CvString szCap;
	if (ePlayer == NO_PLAYER || ePlayer >= MAX_PLAYERS)
	{
		return szCap;
	}
	CvCity* pCapital = GET_PLAYER(ePlayer).getCapitalCity();
	if (pCapital == NULL)
	{
		return szCap;
	}
	CvString szCity = PAEAILogName(pCapital->getName().GetCString());
	for (int i = 0; i < szCity.GetLength(); i++)
	{
		if (szCity[i] == ' ')
		{
			szCity[i] = '_';
		}
	}
	szCap = "(" + szCity + ")";
	return szCap;
}

CvString PAEAILogPlayer(PlayerTypes ePlayer)
{
	CvString szName;
	if (ePlayer == NO_PLAYER || ePlayer >= MAX_PLAYERS)
	{
		szName = "keins";
		return szName;
	}

	const CvPlayer& kPlayer = GET_PLAYER(ePlayer);
	const char* szCiv = "NONE";
	if (kPlayer.getCivilizationType() != NO_CIVILIZATION)
	{
		szCiv = GC.getCivilizationInfo(kPlayer.getCivilizationType()).getType();
		if (strncmp(szCiv, "CIVILIZATION_", 13) == 0)
		{
			szCiv += 13;
		}
	}
	szName.Format("%s/P%d%s", szCiv, (int)ePlayer, kPlayer.isHuman() ? "/Mensch" : "");
	szName += PAEAILogCapital(ePlayer);
	return szName;
}

CvString PAEAILogTeam(TeamTypes eTeam)
{
	CvString szName;
	if (eTeam == NO_TEAM || eTeam >= MAX_TEAMS)
	{
		szName = "keins";
		return szName;
	}

	const CvTeam& kTeam = GET_TEAM(eTeam);
	const char* szCiv = "NONE";
	PlayerTypes eLeader = kTeam.getLeaderID();
	if (eLeader != NO_PLAYER && GET_PLAYER(eLeader).getCivilizationType() != NO_CIVILIZATION)
	{
		szCiv = GC.getCivilizationInfo(GET_PLAYER(eLeader).getCivilizationType()).getType();
		if (strncmp(szCiv, "CIVILIZATION_", 13) == 0)
		{
			szCiv += 13;
		}
	}
	szName.Format("%s/T%d%s", szCiv, (int)eTeam, kTeam.isHuman() ? "/Mensch" : "");
	szName += PAEAILogCapital(eLeader);
	return szName;
}

const char* PAEAILogWarPlan(WarPlanTypes eWarPlan)
{
	switch (eWarPlan)
	{
	case NO_WARPLAN: return "kein";
	case WARPLAN_ATTACKED_RECENT: return "angegriffen-neu";
	case WARPLAN_ATTACKED: return "angegriffen";
	case WARPLAN_PREPARING_LIMITED: return "vorbereitung-begrenzt";
	case WARPLAN_PREPARING_TOTAL: return "vorbereitung-total";
	case WARPLAN_LIMITED: return "begrenzt";
	case WARPLAN_TOTAL: return "total";
	case WARPLAN_DOGPILE: return "dogpile";
	default: return "?";
	}
}

const char* PAEAILogDenial(DenialTypes eDenial)
{
	switch (eDenial)
	{
	case NO_DENIAL: return "keine Absage";
	case DENIAL_JOKING: return "Scherz";
	case DENIAL_VASSAL: return "Krieg nicht moeglich, Friedensvertrag oder Vasall";
	case DENIAL_ATTITUDE: return "Stimmung zu uns";
	case DENIAL_ATTITUDE_THEM: return "Stimmung zum Gegner zu gut";
	case DENIAL_POWER_THEM: return "Gegner zu stark";
	case DENIAL_TOO_MANY_WARS: return "schon Kriegsplaene";
	case DENIAL_NO_GAIN: return "kein Gewinn";
	case DENIAL_CONTACT_THEM: return "kein Kontakt";
	case DENIAL_WORST_ENEMY: return "schlimmster Feind";
	// 7.23 Gruende fuer KAPITULATION
	case DENIAL_POWER_US: return "wir zu stark";
	case DENIAL_POWER_YOU: return "Hegemon zu maechtig";
	case DENIAL_POWER_YOUR_ENEMIES: return "fuerchten Feinde des Hegemons";
	case DENIAL_VICTORY: return "Siegbedingung";
	case DENIAL_WAR_NOT_POSSIBLE_US: return "Krieg gegen Feind des Hegemons nicht moeglich";
	case DENIAL_PEACE_NOT_POSSIBLE_US: return "Frieden mit unserem Feind nicht moeglich";
	case DENIAL_TOO_FAR: return "zu weit weg";
	case DENIAL_RECENT_CANCEL: return "Frieden oder Kuendigung erst kurz her";
	default: return "sonstiges";
	}
}

// Breite Namen fuer das Log, Zeichen bis 255 unveraendert, sonst ?
CvString PAEAILogName(const wchar* szName)
{
	CvString szOut;
	if (szName != NULL)
	{
		for (const wchar* p = szName; *p != 0; p++)
		{
			szOut += (char)((*p < 256) ? *p : '?');
		}
	}
	return szOut;
}

// Aufrufende Python-Funktion, z. B. PAE_Trade.doBuyBonus
CvString PAEAILogPythonCaller()
{
	CvString szCaller = "Python";
	PyFrameObject* pFrame = PyEval_GetFrame();
	if (pFrame != NULL && pFrame->f_code != NULL && PyString_Check(pFrame->f_code->co_filename) && PyString_Check(pFrame->f_code->co_name))
	{
		const char* szFile = PyString_AsString(pFrame->f_code->co_filename);
		const char* szBase = szFile;
		for (const char* p = szFile; *p != 0; p++)
		{
			if (*p == '\\' || *p == '/')
			{
				szBase = p + 1;
			}
		}
		CvString szModule = szBase;
		CvString::size_type iDot = szModule.rfind(".py");
		if (iDot != CvString::npos)
		{
			szModule = szModule.substr(0, iDot);
		}
		szCaller.Format("%s.%s:%d", szModule.c_str(), PyString_AsString(pFrame->f_code->co_name), PyCode_Addr2Line(pFrame->f_code, pFrame->f_lasti));
	}
	return szCaller;
}

int g_aiPAELogResearch[MAX_PLAYERS];

// Absagen beim Kriegsbuendnis nur bei geaendertem Grund
static std::map<int, int> s_mapPAELogAlliance;

bool PAEAILogAllianceChanged(PlayerTypes eAsker, PlayerTypes eAsked, TeamTypes eTarget, int iDenial)
{
	int iKey = ((int)eAsker * MAX_PLAYERS + (int)eAsked) * MAX_TEAMS + (int)eTarget;
	std::map<int, int>::iterator it = s_mapPAELogAlliance.find(iKey);
	if (it != s_mapPAELogAlliance.end() && it->second == iDenial)
	{
		return false;
	}
	s_mapPAELogAlliance[iKey] = iDenial;
	return true;
}

// 7.23 Eintrag je Spieler, Feld und Art nur einmal je Runde, Kios: haelt Belagerung je Gruppe 3 bis 4 Mal
static std::map<int, int> s_mapPAELogOnce;

bool PAEAILogOncePerTurn(PlayerTypes ePlayer, const CvPlot* pPlot, int iType)
{
	int iKey = ((GC.getMapINLINE().plotNumINLINE(pPlot->getX_INLINE(), pPlot->getY_INLINE()) * MAX_PLAYERS) + ePlayer) * 16 + iType;
	int iTurn = GC.getGameINLINE().getGameTurn();
	std::map<int, int>::iterator it = s_mapPAELogOnce.find(iKey);
	if (it != s_mapPAELogOnce.end() && it->second == iTurn)
	{
		return false;
	}
	s_mapPAELogOnce[iKey] = iTurn;
	return true;
}

// 7.23 Grosse Persoenlichkeiten, nur fuer das Log
static IDInfo s_greatReasonUnit;
static CvString s_szGreatReason;
static IDInfo s_greatLoggedUnit;

// Goldenes Zeitalter oder Anfuehrer, also keine Sklaven, Haendler oder Veteranen
bool PAEIsGreatPerson(const CvUnit* pUnit)
{
	return (pUnit->getUnitInfo().isGoldenAge() || pUnit->getUnitInfo().getLeaderExperience() > 0);
}

void PAEAILogGreatReason(const CvUnit* pUnit, const char* szFormat, ...)
{
	if (!PAE_AI_LOG_ON(1) || !PAEIsGreatPerson(pUnit))
	{
		return;
	}
	char buf[512];
	va_list args;
	va_start(args, szFormat);
	_vsnprintf(buf, 512 - 4, szFormat, args);
	va_end(args);
	buf[512 - 4] = 0;
	s_szGreatReason = buf;
	s_greatReasonUnit = pUnit->getIDInfo();
}

void PAEAILogGreatPerson(const CvUnit* pUnit, const char* szFormat, ...)
{
	if (!PAE_AI_LOG_ON(1) || !PAEIsGreatPerson(pUnit))
	{
		return;
	}
	char buf[1024];
	va_list args;
	va_start(args, szFormat);
	_vsnprintf(buf, 1024 - 4, szFormat, args);
	va_end(args);
	buf[1024 - 4] = 0;

	CvString szPlace;
	CvCity* pCity = pUnit->plot()->getPlotCity();
	if (pCity != NULL)
	{
		szPlace.Format(" in %s", PAEAILogName(pCity->getName().GetCString()).c_str());
	}
	CvString szReason;
	if (s_greatReasonUnit == pUnit->getIDInfo() && !s_szGreatReason.empty())
	{
		szReason = ", Grund: " + s_szGreatReason;
		s_szGreatReason.clear();
	}
	PAEAILog("%s GROSSE PERSON %s%s bei %d,%d: %s%s", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(), pUnit->getUnitInfo().getType(), szPlace.c_str(),
		pUnit->getX_INLINE(), pUnit->getY_INLINE(), buf, szReason.c_str());
	s_greatLoggedUnit = pUnit->getIDInfo();
}

void PAEAILogGreatKilled(const CvUnit* pUnit, PlayerTypes ePlayer)
{
	if (!PAE_AI_LOG_ON(1) || !PAEIsGreatPerson(pUnit))
	{
		return;
	}
	if (s_greatLoggedUnit == pUnit->getIDInfo())
	{
		s_greatLoggedUnit.reset();
		return;
	}
	if (s_greatReasonUnit == pUnit->getIDInfo())
	{
		s_szGreatReason.clear();
	}
	if (pUnit->getCapturingPlayer() != NO_PLAYER || ePlayer != NO_PLAYER)
	{
		PAEAILogGreatPerson(pUnit, "verloren an %s", PAEAILogPlayer(pUnit->getCapturingPlayer() != NO_PLAYER ? pUnit->getCapturingPlayer() : ePlayer).c_str());
	}
	else if (PyEval_GetFrame() != NULL)
	{
		PAEAILogGreatPerson(pUnit, "verbraucht oder entfernt durch Python %s", PAEAILogPythonCaller().c_str());
	}
	else
	{
		PAEAILogGreatPerson(pUnit, "verloren oder aufgeloest");
	}
	s_greatLoggedUnit.reset();
}

// Merker fuer Eintraege nur bei Wechsel
bool g_abPAELogWarBrake[MAX_TEAMS];
bool g_abPAELogHegemon[MAX_CIV_TEAMS][MAX_CIV_TEAMS];
int g_aiPAELogOverstretch[MAX_PLAYERS];
CvString g_aszPAELogWarCheck[MAX_TEAMS];
int g_aiPAELogStrategy[MAX_PLAYERS];

void PAEAILogReset()
{
	s_mapPAELogAlliance.clear();
	s_mapPAELogOnce.clear();
	s_greatReasonUnit.reset();
	s_greatLoggedUnit.reset();
	s_szGreatReason.clear();
	for (int iI = 0; iI < MAX_TEAMS; iI++)
	{
		g_abPAELogWarBrake[iI] = false;
		g_aszPAELogWarCheck[iI].clear();
	}
	for (int iI = 0; iI < MAX_CIV_TEAMS; iI++)
	{
		for (int iJ = 0; iJ < MAX_CIV_TEAMS; iJ++)
		{
			g_abPAELogHegemon[iI][iJ] = false;
		}
	}
	for (int iI = 0; iI < MAX_PLAYERS; iI++)
	{
		g_aiPAELogOverstretch[iI] = 0;
		g_aiPAELogStrategy[iI] = -1;
		g_aiPAELogResearch[iI] = -1;
	}
}

// 7.23 Militaer- und Wirtschaftsstrategien der KI als Text
CvString PAEAILogStrategyNames(int iHash)
{
	CvString szNames;
	if (iHash & AI_STRATEGY_DAGGER) szNames += "Fruehangriff ";
	if (iHash & AI_STRATEGY_CRUSH) szNames += "Grossangriff ";
	if (iHash & AI_STRATEGY_FINAL_WAR) szNames += "Endkrieg ";
	if (iHash & AI_STRATEGY_LAST_STAND) szNames += "LetztesGefecht ";
	if (iHash & AI_STRATEGY_LAND_BLITZ) szNames += "Blitzkrieg ";
	if (iHash & AI_STRATEGY_FASTMOVERS) szNames += "Schnelle ";
	if (iHash & AI_STRATEGY_GET_BETTER_UNITS) szNames += "BessereEinheiten ";
	if (iHash & AI_STRATEGY_PEACE) szNames += "Frieden ";
	if (iHash & AI_STRATEGY_PRODUCTION) szNames += "Produktion ";
	if (iHash & AI_STRATEGY_MISSIONARY) szNames += "Missionare ";
	if (szNames.empty())
	{
		szNames = "keine";
	}
	return szNames;
}

// Strategiewechsel, nur bei Aenderung
void PAEAILogStrategy(PlayerTypes ePlayer, int iHash)
{
	iHash &= (AI_STRATEGY_DAGGER | AI_STRATEGY_CRUSH | AI_STRATEGY_FINAL_WAR | AI_STRATEGY_LAST_STAND | AI_STRATEGY_LAND_BLITZ | AI_STRATEGY_FASTMOVERS | AI_STRATEGY_GET_BETTER_UNITS | AI_STRATEGY_PEACE | AI_STRATEGY_PRODUCTION | AI_STRATEGY_MISSIONARY);
	if (!PAE_AI_LOG_ON(1) || ePlayer == NO_PLAYER || ePlayer >= MAX_CIV_PLAYERS || GET_PLAYER(ePlayer).isHuman())
	{
		return;
	}
	int iOld = g_aiPAELogStrategy[ePlayer];
	g_aiPAELogStrategy[ePlayer] = iHash;
	if (iOld == iHash)
	{
		return;
	}
	if (iOld == -1)
	{
		PAEAILog("%s STRATEGIE: %s", PAEAILogPlayer(ePlayer).c_str(), PAEAILogStrategyNames(iHash).c_str());
		return;
	}
	int iOn = iHash & ~iOld;
	int iOff = iOld & ~iHash;
	PAEAILog("%s STRATEGIE neu: %s, beendet: %s", PAEAILogPlayer(ePlayer).c_str(), iOn ? PAEAILogStrategyNames(iOn).c_str() : "-", iOff ? PAEAILogStrategyNames(iOff).c_str() : "-");
}

// Lagebericht eines KI-Spielers
void PAEAILogStatus(PlayerTypes ePlayer, int iStrategyHash)
{
	CvPlayerAI& kPlayer = GET_PLAYER(ePlayer);
	CvTeamAI& kTeam = GET_TEAM(kPlayer.getTeam());
	int iEnemyPower = 0;
	int iWars = 0;
	for (int iI = 0; iI < MAX_CIV_TEAMS; iI++)
	{
		if (iI != kPlayer.getTeam() && GET_TEAM((TeamTypes)iI).isAlive() && kTeam.isAtWar((TeamTypes)iI))
		{
			iEnemyPower += GET_TEAM((TeamTypes)iI).getPower(true);
			iWars++;
		}
	}
	PAEAILog("%s LAGE: Staedte %d, Bevoelkerung %d, Macht %d, Feinde %d mit Macht %d, Gold %d (%+d je Runde), Forschung %d%%, Einheitenkosten %d, Finanznot %d, ueberlastet %d, Strategie %s",
		PAEAILogPlayer(ePlayer).c_str(), kPlayer.getNumCities(), kPlayer.getTotalPopulation(), kPlayer.getPower(), iWars, iEnemyPower,
		kPlayer.getGold(), kPlayer.calculateGoldRate(), kPlayer.getCommercePercent(COMMERCE_RESEARCH), kPlayer.calculateUnitCost(), kPlayer.AI_isFinancialTrouble() ? 1 : 0, kPlayer.AI_isPAEOverstretched() ? 1 : 0,
		PAEAILogStrategyNames(iStrategyHash).c_str());
}

// Handel zwischen Spielern, Krieg, Frieden, Pakte und Vasallen stehen schon bei CvTeam
void PAEAILogTrade(const TradeData& trade, PlayerTypes eFromPlayer, PlayerTypes eToPlayer)
{
	int iLevel = 0;
	CvString szWhat;
	switch (trade.m_eItemType)
	{
	case TRADE_RESOURCES:
		iLevel = (GC.getBonusInfo((BonusTypes)trade.m_iData).getAIObjective() > 0) ? 1 : 2;
		szWhat.Format("Ressource %s", GC.getBonusInfo((BonusTypes)trade.m_iData).getType());
		break;
	case TRADE_TECHNOLOGIES:
		iLevel = 2;
		szWhat.Format("Technologie %s", GC.getTechInfo((TechTypes)trade.m_iData).getType());
		break;
	case TRADE_GOLD:
		iLevel = 2;
		szWhat.Format("%d Gold", trade.m_iData);
		break;
	case TRADE_GOLD_PER_TURN:
		iLevel = 2;
		szWhat.Format("%d Gold je Runde", trade.m_iData);
		break;
	case TRADE_OPEN_BORDERS:
		iLevel = 2;
		szWhat = "offene Grenzen";
		break;
	case TRADE_CITIES:
		iLevel = 1;
		szWhat = "eine Stadt";
		break;
	case TRADE_EMBARGO:
		iLevel = 1;
		szWhat.Format("Embargo gegen %s", PAEAILogTeam((TeamTypes)trade.m_iData).c_str());
		break;
	case TRADE_CIVIC:
		iLevel = 1;
		szWhat.Format("Staatsform %s", GC.getCivicInfo((CivicTypes)trade.m_iData).getType());
		break;
	case TRADE_RELIGION:
		iLevel = 1;
		szWhat.Format("Religion %s", GC.getReligionInfo((ReligionTypes)trade.m_iData).getType());
		break;
	default:
		return;
	}
	if (PAE_AI_LOG_ON(iLevel))
	{
		PAEAILog("%s HANDEL gibt %s an %s", PAEAILogPlayer(eFromPlayer).c_str(), szWhat.c_str(), PAEAILogPlayer(eToPlayer).c_str());
	}
}
