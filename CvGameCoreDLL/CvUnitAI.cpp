// unitAI.cpp

#include "CvGameCoreDLL.h"
#include "CvUnitAI.h"
#include "CvMap.h"
#include "CvArea.h"
#include "CvPlot.h"
#include "CvGlobals.h"
#include "CvGameAI.h"
#include "CvTeamAI.h"
#include "CvPlayerAI.h"
#include "CvGameCoreUtils.h"
#include "PAEAILog.h"
#include "CvRandom.h"
#include "CyUnit.h"
#include "CyArgsList.h"
#include "CvDLLPythonIFaceBase.h"
#include "CvInfos.h"
#include "FProfiler.h"
#include "FAStarNode.h"

// interface uses
#include "CvDLLInterfaceIFaceBase.h"
#include "CvDLLFAStarIFaceBase.h"

#define FOUND_RANGE				(7)

// 7.23 Diagnose: fand ein befohlener Angriff statt? Zaehlt Verteidiger am Ziel und eigene Einheiten am Start
static int PAEAttackCountDefenders(const CvPlot* pTo, PlayerTypes eOwner)
{
	int iCount = 0;
	for (CLLNode<IDInfo>* pNode = pTo->headUnitNode(); pNode != NULL; pNode = pTo->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit != NULL && pUnit->getOwnerINLINE() != eOwner && pUnit->canDefend())
		{
			iCount++;
		}
	}
	return iCount;
}

static bool PAEAttackStarted(const CvPlot* pFrom, const CvPlot* pTo, PlayerTypes eOwner, int iOwnBefore, int iDefBefore)
{
	if (PAEAttackCountDefenders(pTo, eOwner) < iDefBefore || pFrom->plotCount(PUF_isPlayer, eOwner) < iOwnBefore || pTo->plotCount(PUF_isPlayer, eOwner) > 0)
	{
		return true;
	}
	for (CLLNode<IDInfo>* pNode = pFrom->headUnitNode(); pNode != NULL; pNode = pFrom->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit != NULL && pUnit->getOwnerINLINE() == eOwner && (pUnit->isMadeAttack() || pUnit->getCombatTimer() > 0 || pUnit->isFighting()))
		{
			return true;
		}
	}
	return false;
}

// 7.23 Greift schon eine eigene Einheit dieses Feld an (Kampf-Timer laeuft, z. B. Pause nach dem Abwehrschuss)?
static bool PAEPlotAttackPending(const CvPlot* pTarget, PlayerTypes eOwner)
{
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdj = plotDirection(pTarget->getX_INLINE(), pTarget->getY_INLINE(), (DirectionTypes)iDir);
		if (pAdj == NULL)
		{
			continue;
		}
		for (CLLNode<IDInfo>* pNode = pAdj->headUnitNode(); pNode != NULL; pNode = pAdj->nextUnitNode(pNode))
		{
			CvUnit* pUnit = ::getUnit(pNode->m_data);
			if (pUnit != NULL && pUnit->getOwnerINLINE() == eOwner && pUnit->getCombatTimer() > 0 && pUnit->getAttackPlot() == pTarget)
			{
				return true;
			}
		}
	}
	return false;
}

// 7.23 PAE-Kampfrunden: erwarteter Schaden der beweglichen Angreifer einer Gruppe in dieser Runde gegen eine Stadt.
// Jede Einheit gegen den besten Verteidiger, Einheiten mit mehr als 40 Prozent Todesrisiko zaehlen nicht.
// Dazu Trefferpunkte und Heilung der Verteidiger bis zur naechsten Runde
static void PAEStackAssault(CvSelectionGroup* pGroup, CvPlot* pCityPlot, PlayerTypes eOwner, int& iExpDamage, int& iDefHP, int& iHeal, int& iUsable, int& iMaxDeath)
{
	iExpDamage = 0;
	iDefHP = 0;
	iHeal = 0;
	iUsable = 0;
	iMaxDeath = 0;
	int iHealSum = 0;
	int iNumDef = 0;
	for (CLLNode<IDInfo>* pNode = pCityPlot->headUnitNode(); pNode != NULL; pNode = pCityPlot->nextUnitNode(pNode))
	{
		CvUnit* pDef = ::getUnit(pNode->m_data);
		if (pDef != NULL && pDef->getOwnerINLINE() != eOwner && pDef->canDefend())
		{
			iDefHP += pDef->currHitPoints();
			iHealSum += pDef->healRate(pCityPlot);
			iNumDef++;
		}
	}
	if (pGroup == NULL)
	{
		return;
	}
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL || !pUnit->canAttack() || !pUnit->canMove() || !pUnit->canMoveInto(pCityPlot, true))
		{
			continue;
		}
		CvUnit* pDef = pCityPlot->getBestDefender(NO_PLAYER, eOwner, pUnit, true);
		if (pDef == NULL)
		{
			continue;
		}
		int iKill, iDeath, iDefDmg, iAttDmg;
		PAEpredictCombat(pUnit, pDef, pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
		if (iDeath <= 40)
		{
			iExpDamage += iDefDmg;
			iUsable++;
			iMaxDeath = std::max(iMaxDeath, iDeath); // 7.23 nur Einheiten, die mitstuermen (riskantere bleiben stehen)
		}
	}
	// 7.23 heilen koennen nur die getroffenen Verteidiger: der Schaden trifft den jeweils besten Verteidiger,
	// etwa ein Verteidiger je 25 TP Schaden; vorher zaehlte die Heilung aller Verteidiger (Schaden immer gleich Heilung)
	if (iNumDef > 0)
	{
		int iHit = std::min(iNumDef, std::max(1, (iExpDamage + 24) / 25));
		iHeal = (iHealSum * iHit) / iNumDef;
	}
	// bis zur naechsten Runde heilt hoechstens der Schaden, den wir anrichten
	iHeal = std::min(iHeal, iExpDamage);
}

// 7.23 Einnahme in dieser Runde? Angriffe der Reihe nach durchrechnen, jeder gegen den Verteidiger mit den meisten
// Rest-TP, dessen TP sinken um den erwarteten Schaden. Fallen alle Verteidiger, stuermt der ganze Stapel
// mit Todesrisiko bis iMaxRisk. PAEStackAssault rechnete jeden Angriff gegen den unversehrten besten Verteidiger:
// Pikten vor Caledonier T94 mit 9 Angreifern gegen 3 Verteidiger mit zusammen 138 TP, erwartet nur 37 Schaden
static bool PAEStackCaptureSim(CvSelectionGroup* pGroup, CvPlot* pCityPlot, PlayerTypes eOwner, int iMaxRisk, int& iUsed, int& iMaxDeath)
{
	iUsed = 0;
	iMaxDeath = 0;
	if (pGroup == NULL || !pCityPlot->isCity())
	{
		return false;
	}
	std::vector<CvUnit*> apDef;
	std::vector<int> aiHP;
	for (CLLNode<IDInfo>* pNode = pCityPlot->headUnitNode(); pNode != NULL; pNode = pCityPlot->nextUnitNode(pNode))
	{
		CvUnit* pDef = ::getUnit(pNode->m_data);
		if (pDef != NULL && pDef->getOwnerINLINE() != eOwner && pDef->canDefend())
		{
			apDef.push_back(pDef);
			aiHP.push_back(pDef->currHitPoints());
		}
	}
	if (apDef.empty())
	{
		return false;
	}
	int iLeft = (int)apDef.size();
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL && iLeft > 0; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL || !pUnit->canAttack() || !pUnit->canMove() || !pUnit->canMoveInto(pCityPlot, true))
		{
			continue;
		}
		int iBest = -1;
		for (int i = 0; i < (int)apDef.size(); i++)
		{
			if (aiHP[i] > 0 && (iBest == -1 || aiHP[i] > aiHP[iBest]))
			{
				iBest = i;
			}
		}
		if (iBest == -1)
		{
			break;
		}
		int iKill, iDeath, iDefDmg, iAttDmg;
		PAEpredictCombat(pUnit, apDef[iBest], pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
		if (iDeath > iMaxRisk)
		{
			continue;
		}
		iUsed++;
		iMaxDeath = std::max(iMaxDeath, iDeath);
		aiHP[iBest] -= std::max(iDefDmg, (aiHP[iBest] * iKill) / 100);
		if (aiHP[iBest] <= 0)
		{
			iLeft--;
		}
	}
	return (iLeft == 0);
}

static int PAEFireRangedNeighbours(CvPlot* pCityPlot, PlayerTypes eOwner, const CvSelectionGroup* pExclude); // 7.23 unten

// 7.23 Verteidiger einer Stadt unter halber Kraft: Rest-TP aller Verteidiger zusammen unter der Haelfte ihrer vollen TP
static bool PAECityDefendersHalf(const CvPlot* pCityPlot, PlayerTypes eOwner)
{
	int iCur = 0;
	int iMax = 0;
	for (CLLNode<IDInfo>* pNode = pCityPlot->headUnitNode(); pNode != NULL; pNode = pCityPlot->nextUnitNode(pNode))
	{
		CvUnit* pDef = ::getUnit(pNode->m_data);
		if (pDef != NULL && pDef->getOwnerINLINE() != eOwner && pDef->canDefend())
		{
			iCur += pDef->currHitPoints();
			iMax += pDef->maxHitPoints();
		}
	}
	return (iMax > 0 && iCur * 2 < iMax);
}

// 7.23 Sinken die Rest-TP der Verteidiger? Je Angreifer und Stadt der erste Wert jeder Runde (nach ihrer Heilung),
// verglichen mit dem der Vorrunde. Erster Blick zaehlt als sinkend. Nicht gespeichert.
// Pikten vor Atrebates T172 bis T189: Stapel blieb voll verletzt, Verteidiger heilten von 136 auf 242 TP
struct PAEDefTrend { int iTurn; int iPrev; int iCur; };
static std::map<std::pair<int, int>, PAEDefTrend> s_mapPAEDefTrend;
static bool PAECityDefendersFalling(const CvPlot* pCityPlot, PlayerTypes eOwner, int& iPrevHP)
{
	int iHP = 0;
	for (CLLNode<IDInfo>* pNode = pCityPlot->headUnitNode(); pNode != NULL; pNode = pCityPlot->nextUnitNode(pNode))
	{
		CvUnit* pDef = ::getUnit(pNode->m_data);
		if (pDef != NULL && pDef->getOwnerINLINE() != eOwner && pDef->canDefend())
		{
			iHP += pDef->currHitPoints();
		}
	}
	int iTurn = GC.getGameINLINE().getGameTurn();
	std::pair<int, int> key = std::make_pair((int)eOwner, GC.getMapINLINE().plotNumINLINE(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()));
	std::map<std::pair<int, int>, PAEDefTrend>::iterator it = s_mapPAEDefTrend.find(key);
	if (it == s_mapPAEDefTrend.end() || it->second.iTurn != iTurn)
	{
		PAEDefTrend kNew;
		kNew.iTurn = iTurn;
		kNew.iPrev = (it != s_mapPAEDefTrend.end() && it->second.iTurn == iTurn - 1) ? it->second.iCur : -1;
		kNew.iCur = iHP;
		s_mapPAEDefTrend[key] = kNew;
		it = s_mapPAEDefTrend.find(key);
	}
	iPrevHP = it->second.iPrev;
	return (it->second.iPrev < 0 || it->second.iCur < it->second.iPrev);
}

// 7.23 Belagerung sicher? Kein sichtbarer feindlicher Angreifer im Umkreis 3 ausser in der Stadt selbst,
// der fast so stark ist wie unser bester Verteidiger, und alle zusammen nicht ueber 150 Prozent
static bool PAESiegeSafe(const CvUnit* pHead, const CvPlot* pCityPlot)
{
	const CvPlot* pOurPlot = pHead->plot();
	CvUnit* pOurDef = pOurPlot->getBestDefender(pHead->getOwnerINLINE());
	if (pOurDef == NULL)
	{
		return false;
	}
	int iSum = 0;
	for (int iDX = -3; iDX <= 3; iDX++)
	{
		for (int iDY = -3; iDY <= 3; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pOurPlot->getX_INLINE(), pOurPlot->getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot == pCityPlot || !pLoopPlot->isVisible(pHead->getTeam(), false))
			{
				continue;
			}
			for (CLLNode<IDInfo>* pNode = pLoopPlot->headUnitNode(); pNode != NULL; pNode = pLoopPlot->nextUnitNode(pNode))
			{
				CvUnit* pUnit = ::getUnit(pNode->m_data);
				if (pUnit == NULL || !pUnit->canAttack() || pUnit->getDomainType() != DOMAIN_LAND || !pHead->isEnemy(pUnit->getTeam(), pLoopPlot) || pUnit->isInvisible(pHead->getTeam(), false))
				{
					continue;
				}
				int iTheirStr = pUnit->currCombatStr(NULL, NULL);
				int iOurStr = pOurDef->currCombatStr(pOurPlot, pUnit);
				if (iTheirStr * 100 >= iOurStr * 90)
				{
					return false;
				}
				iSum += iTheirStr;
				if (iSum * 100 >= iOurStr * 150)
				{
					return false;
				}
			}
		}
	}
	return true;
}

// 7.23 Einheiten einer Gruppe, die angreifen koennen (Rammbock zaehlt nicht)
static int PAEGroupAttackers(CvSelectionGroup* pGroup)
{
	int iCount = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit != NULL && pUnit->canAttack())
		{
			iCount++;
		}
	}
	return iCount;
}

// 7.23 Rueckzug von einer Stadt merken: Spieler und Stadtfeld -> Runde und Zahl der Angreifer, nicht im Spielstand
// Griechen zogen von T163 bis T232 jede Runde vor Westgoten und wieder ab, Sumer 40 mal vor Assur
static std::map<std::pair<int, int>, std::pair<int, int> > s_mapPAESiegeRetreat;

static void PAENoteSiegeRetreat(const CvUnit* pUnit, const CvPlot* pCityPlot, int iAttackers)
{
	s_mapPAESiegeRetreat[std::make_pair((int)pUnit->getOwnerINLINE(), GC.getMapINLINE().plotNumINLINE(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()))] =
		std::make_pair(GC.getGameINLINE().getGameTurn(), iAttackers);
}

// 10 Runden nach dem Rueckzug nur mit deutlich mehr Angreifern zurueck: halb so viele mehr, mindestens 2
static bool PAESiegeRetreatBlocks(CvUnit* pUnit, const CvCity* pCity)
{
	if (pUnit->isHuman() || pCity == NULL)
	{
		return false;
	}
	std::map<std::pair<int, int>, std::pair<int, int> >::iterator it = s_mapPAESiegeRetreat.find(std::make_pair((int)pUnit->getOwnerINLINE(), GC.getMapINLINE().plotNumINLINE(pCity->getX_INLINE(), pCity->getY_INLINE())));
	if (it == s_mapPAESiegeRetreat.end())
	{
		return false;
	}
	if (GC.getGameINLINE().getGameTurn() - it->second.first > 10)
	{
		s_mapPAESiegeRetreat.erase(it);
		return false;
	}
	int iOld = it->second.second;
	return (PAEGroupAttackers(pUnit->getGroup()) < std::max(iOld + 2, (iOld * 3) / 2));
}

// 7.23 Wachen einer eigenen Stadt ohne diese Gruppe und ohne Stadtangreifer, die mit dem Stapel weiterziehen
static int PAECityGuardCount(const CvPlot* pPlot, PlayerTypes eOwner, const CvSelectionGroup* pGroup)
{
	int iCount = 0;
	for (CLLNode<IDInfo>* pNode = pPlot->headUnitNode(); pNode != NULL; pNode = pPlot->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		// 7.23 nur Einheiten, die im Buergerkrieg zaehlen (isMilitaryHappiness), l36 Petra
		if (pLoopUnit == NULL || pLoopUnit->getOwnerINLINE() != eOwner || pLoopUnit->getGroup() == pGroup || !pLoopUnit->canDefend() || !pLoopUnit->isMilitaryHappiness())
		{
			continue;
		}
		if (pLoopUnit->AI_getUnitAIType() == UNITAI_ATTACK_CITY || pLoopUnit->AI_getUnitAIType() == UNITAI_ATTACK)
		{
			continue;
		}
		iCount++;
	}
	return iCount;
}

// 7.23 eigene Stadt ohne Wache: die staerkste Einheit der Gruppe bleibt als Wache
// Hallstatt T55 leer, der ganze Stapel zog zum Barbarenzug, Kelten ausgeschieden
// Thueringer T94 eine Runde nach der Eroberung leer, der Stapel zog zum Heilen ab
// Rueckgabe true, wenn pUnit selbst die Wache ist
static bool PAELeaveCityGuard(CvUnit* pUnit)
{
	if (pUnit->isHuman() || pUnit->isBarbarian() || pUnit->getDomainType() != DOMAIN_LAND)
	{
		return false;
	}
	CvPlot* pPlot = pUnit->plot();
	CvCity* pCity = pPlot->getPlotCity();
	if (pCity == NULL || pCity->getOwnerINLINE() != pUnit->getOwnerINLINE())
	{
		return false;
	}
	CvSelectionGroup* pGroup = pUnit->getGroup();
	if (PAECityGuardCount(pPlot, pUnit->getOwnerINLINE(), pGroup) > 0)
	{
		return false;
	}
	CvUnit* pBest = NULL;
	int iBestValue = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		if (pLoopUnit == NULL || !pLoopUnit->canDefend() || pLoopUnit->isCargo() || !pLoopUnit->isMilitaryHappiness())
		{
			continue;
		}
		int iValue = 1 + pLoopUnit->currEffectiveStr(pPlot, NULL);
		if (iValue > iBestValue)
		{
			iBestValue = iValue;
			pBest = pLoopUnit;
		}
	}
	if (pBest == NULL)
	{
		return false;
	}
	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s STADT %s: %s bleibt als Wache, Grund: Stadt sonst ohne Verteidiger, Gruppe %d Einheiten", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(),
			PAEAILogName(pCity->getName().GetCString()).c_str(), GC.getUnitInfo(pBest->getUnitType()).getType(), pGroup->getNumUnits());
	}
	if (pGroup->getNumUnits() > 1)
	{
		pBest->joinGroup(NULL);
	}
	pBest->AI_setUnitAIType(UNITAI_CITY_DEFENSE);
	pBest->getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
	return (pBest == pUnit);
}

// Sturm lohnt, wenn der Schaden nach Abzug der Heilung je Runde mindestens 15 Prozent der Verteidiger-TP abtraegt
// 7.23 Zermuerben: ohne Todesrisiko (hoechstens 10 Prozent bei allen Stuermenden) schon ab 5 Prozent
// (Greek Poleis: Lydien hielt Cyzirus 15 Runden mit 12 bis 17 gegen 7 bis 9 ohne Sturm, netto ca. 5 Prozent je Runde)
// 7.23 bei doppelter Ueberzahl ohne Todesrisiko schon ab 3 Prozent, Knossos stand 6 Runden vor Kydonia 8 gegen 4 mit netto 4 Prozent
static bool PAEStackShouldStorm(int iExpDamage, int iDefHP, int iHeal, int iMaxDeath, int iAttackers, int iDefenders)
{
	int iPercent = 15;
	if (iMaxDeath <= 10)
	{
		iPercent = (iDefenders > 0 && iAttackers >= 2 * iDefenders) ? 3 : 5;
	}
	return (iDefHP > 0 && iExpDamage > iHeal && (iExpDamage - iHeal) * 100 >= iDefHP * iPercent);
}

// Moegliche Gruende, warum CvUnit::attack abbricht: Feld im Kampf (auch haengender Kampfstatus), laufender Kampf-Timer
static CvString PAEAttackBlockInfo(const CvPlot* pFrom, const CvPlot* pTo, PlayerTypes eOwner)
{
	CvString szInfo;
	const CvPlot* apPlots[2] = { pFrom, pTo };
	for (int i = 0; i < 2; i++)
	{
		for (CLLNode<IDInfo>* pNode = apPlots[i]->headUnitNode(); pNode != NULL; pNode = apPlots[i]->nextUnitNode(pNode))
		{
			CvUnit* pUnit = ::getUnit(pNode->m_data);
			if (pUnit == NULL)
			{
				continue;
			}
			if (pUnit->isFighting() || pUnit->getCombatTimer() > 0)
			{
				CvUnit* pOther = pUnit->getCombatUnit();
				szInfo += CvString::format("%s im Kampf: %s P%d gegen %s, Timer %d; ", (i == 0) ? "Startfeld" : "Zielfeld", GC.getUnitInfo(pUnit->getUnitType()).getType(), pUnit->getOwnerINLINE(),
					(pOther != NULL) ? GC.getUnitInfo(pOther->getUnitType()).getType() : "niemand", pUnit->getCombatTimer());
			}
		}
	}
	if (szInfo.empty())
	{
		szInfo = "kein Kampfstatus gefunden";
	}
	return szInfo;
}

// Public Functions...

CvUnitAI::CvUnitAI()
{
	AI_reset();
}


CvUnitAI::~CvUnitAI()
{
	AI_uninit();
}


void CvUnitAI::AI_init(UnitAITypes eUnitAI)
{
	AI_reset(eUnitAI);

	//--------------------------------
	// Init other game data
	AI_setBirthmark(GC.getGameINLINE().getSorenRandNum(10000, "AI Unit Birthmark"));

	FAssertMsg(AI_getUnitAIType() != NO_UNITAI, "AI_getUnitAIType() is not expected to be equal with NO_UNITAI");
	area()->changeNumAIUnits(getOwnerINLINE(), AI_getUnitAIType(), 1);
	GET_PLAYER(getOwnerINLINE()).AI_changeNumAIUnits(AI_getUnitAIType(), 1);
}


void CvUnitAI::AI_uninit()
{
}


void CvUnitAI::AI_reset(UnitAITypes eUnitAI)
{
	AI_uninit();

	m_iBirthmark = 0;

	m_eUnitAIType = eUnitAI;
	
	m_iAutomatedAbortTurn = -1;
}

// AI_update returns true when we should abort the loop and wait until next slice
bool CvUnitAI::AI_update()
{
	PAE_PROFILE_SCOPE("Einheit AI_update"); // 7.19.2 Zeitmessung
	PROFILE_FUNC();

	CvUnit* pTransportUnit;

	FAssertMsg(canMove(), "canMove is expected to be true");
	FAssertMsg(isGroupHead(), "isGroupHead is expected to be true"); // XXX is this a good idea???

	// allow python to handle it
	// PAE 7.22 Vorfilter: Python AI_unitUpdate tut nur etwas fuer KI-Spieler.
	// Barbaren-Tiere behandelt es nur in einer Stadt oder auf Dunklem Eis
	bool bCallPython = !isHuman();
	if (bCallPython && isBarbarian() && AI_getUnitAIType() == UNITAI_ANIMAL)
	{
		bCallPython = (plot()->isCity() || plot()->getFeatureType() == (FeatureTypes)PAE_INFO_TYPE("FEATURE_DARK_ICE"));
	}
	// 7.23 Jaeger baut Lager, erst danach jagt er in Python neben der Stadt
	if (bCallPython && AI_hunterBuildCamp())
	{
		return false;
	}
	// 7.24 Legion baut Kastell, vor der Ausbildung in Python
	if (bCallPython && AI_legionBuildKastell())
	{
		return false;
	}
	if (bCallPython)
	{
		CyUnit* pyUnit = new CyUnit(this);
		CyArgsList argsList;
		argsList.add(gDLL->getPythonIFace()->makePythonObject(pyUnit));	// pass in unit class
		long lResult=0;
		PAE_PYCALL(PYGameModule, "AI_unitUpdate", argsList.makeFunctionArgs(), &lResult);
		delete pyUnit;	// python fxn must not hold on to this pointer
		if (lResult == 1)
		{
			return false;
		}
	}

	if (getDomainType() == DOMAIN_LAND)
	{
		// BTS
		//if (plot()->isWater() && !canMoveAllTerrain())
		// PAE: river ford ist ein Wasser-Plot, Landeinheiten duerfen von dort weiterziehen
		// PAE 7.19.2: Eis
		if (plot()->isWater() && !canMoveAllTerrain() && plot()->getTerrainType() != (TerrainTypes)PAE_INFO_TYPE("TERRAIN_RIVER_FORD") && !plot()->isIce())
		{
			getGroup()->pushMission(MISSION_SKIP);
			return false;
		}
		else
		{
			pTransportUnit = getTransportUnit();

			if (pTransportUnit != NULL)
			{
				if (pTransportUnit->getGroup()->hasMoved() || (pTransportUnit->getGroup()->headMissionQueueNode() != NULL))
				{
					getGroup()->pushMission(MISSION_SKIP);
					return false;
				}
			}
		}
	}

	// 7.23 Goldkarren: eigene KI, die Haendler-KI schickte sie sonst zurueck in die naechste Stadt
	if (!isHuman() && !isBarbarian() && getTransportUnit() == NULL)
	{
		static UnitTypes eGoldCart = (UnitTypes)PAE_INFO_TYPE("UNIT_GOLDKARREN");
		if (getUnitType() == eGoldCart)
		{
			AI_treasureMove();
			return false;
		}
	}

	if (AI_afterAttack())
	{
		return false;
	}

	// PAE: KI-Einheiten verlassen Felder, die der Einheit schaden (Seuche, Waldbrand), auch bei Belagerung oder wenn befestigt
	if (getDomainType() == DOMAIN_LAND && !plot()->isCity() && plot()->getFeatureType() != NO_FEATURE && GC.getFeatureInfo(plot()->getFeatureType()).getTurnDamage() > 0)
	{
		CvPlot* pBestPlot = NULL;
		int iBestDanger = MAX_INT;
		for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
		{
			CvPlot* pLoopPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
			if (pLoopPlot != NULL && canMoveInto(pLoopPlot))
			{
				if (pLoopPlot->getFeatureType() == NO_FEATURE || GC.getFeatureInfo(pLoopPlot->getFeatureType()).getTurnDamage() == 0)
				{
					int iDanger = GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(pLoopPlot, 1);
					if (iDanger < iBestDanger)
					{
						iBestDanger = iDanger;
						pBestPlot = pLoopPlot;
					}
				}
			}
		}
		if (pBestPlot != NULL)
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return false;
		}
	}

	// 7.23 Barbaren: Staedte auch stuermen statt nur zu beschiessen
	if (isBarbarian() && AI_barbStorm())
	{
		return false;
	}

	// 7.23 Fernstapel jenseits eines Flusses, fuer jede KI-Rolle des Anfuehrers (Wache als Kopf zog sonst zum Heilen)
	if (!getGroup()->isAutomated() && getDomainType() == DOMAIN_LAND && getTransportUnit() == NULL && AI_rangedSiegeGroup())
	{
		return false;
	}

	// 7.23 frisch uebernommene Stadt halten oder Verteidiger dorthin schicken
	// 7.23 Siedler ohne Begleitschutz geht vor
	if (!getGroup()->isAutomated() && AI_escortSettler())
	{
		return false;
	}
	if (!getGroup()->isAutomated() && AI_guardNewCity())
	{
		return false;
	}

	// PAE 7.23 schutzlose Beute in Reichweite wie Strandgut sofort einsammeln
	if (!getGroup()->isAutomated() && AI_grabLoot(2))
	{
		return false;
	}

	// PAE 7.23 Verbesserung im Feindesland direkt an der eigenen Grenze mit 1 oder 2 Einheiten pluendern
	if (!getGroup()->isAutomated() && AI_pillageBorder(2))
	{
		return false;
	}

	// PAE 7.23 Heiler schliesst sich einem Angriffsstapel ohne Heiler an
	if (!getGroup()->isAutomated() && AI_healerJoinStack())
	{
		return false;
	}

	// PAE 7.23 Verteidiger einer Stadt toetet leichte Beute im Umkreis, wenn es keine Falle ist
	if (!getGroup()->isAutomated() && AI_huntNearCity(2, 85))
	{
		return false;
	}

	if (getGroup()->isAutomated())
	{
		switch (getGroup()->getAutomateType())
		{
		case AUTOMATE_BUILD:
			if (AI_getUnitAIType() == UNITAI_WORKER)
			{
				AI_workerMove();
			}
			else if (AI_getUnitAIType() == UNITAI_WORKER_SEA)
			{
				AI_workerSeaMove();
			}
			else
			{
				FAssert(false);
			}
			break;

		case AUTOMATE_NETWORK:
			AI_networkAutomated();
			// XXX else wake up???
			break;

		case AUTOMATE_CITY:
			AI_cityAutomated();
			// XXX else wake up???
			break;

		case AUTOMATE_EXPLORE:
			switch (getDomainType())
			{
			case DOMAIN_SEA:
				AI_exploreSeaMove();
				break;

			case DOMAIN_AIR:
				// if we are cargo (on a carrier), hold if the carrier is not done moving yet
				pTransportUnit = getTransportUnit();
				if (pTransportUnit != NULL)
				{
					if (pTransportUnit->isAutomated() && pTransportUnit->canMove() && pTransportUnit->getGroup()->getActivityType() != ACTIVITY_HOLD)
					{
						getGroup()->pushMission(MISSION_SKIP);
						break;
					}
				}
				break;

			case DOMAIN_LAND:
				AI_exploreMove();
				break;

			default:
				FAssert(false);
				break;
			}
			
			// if we have air cargo (we are a carrier), and we done moving, explore with the aircraft as well
			if (hasCargo() && domainCargo() == DOMAIN_AIR && (!canMove() || getGroup()->getActivityType() == ACTIVITY_HOLD))
			{
				std::vector<CvUnit*> aCargoUnits;
				getCargoUnits(aCargoUnits);
				for (uint i = 0; i < aCargoUnits.size() && isAutomated(); ++i)
				{
					CvUnit* pCargoUnit = aCargoUnits[i];
					if (pCargoUnit->getDomainType() == DOMAIN_AIR)
					{
						if (pCargoUnit->canMove())
						{
							pCargoUnit->getGroup()->setAutomateType(AUTOMATE_EXPLORE);
							pCargoUnit->getGroup()->setActivityType(ACTIVITY_AWAKE);
						}
					}
				}
			}
			break;

		case AUTOMATE_RELIGION:
			if (AI_getUnitAIType() == UNITAI_MISSIONARY)
			{
				AI_missionaryMove();
			}
			break;

		default:
			FAssert(false);
			break;
		}
	
		// if no longer automated, then we want to bail
		return !getGroup()->isAutomated();
	}
	else
	{
		switch (AI_getUnitAIType())
		{
		case UNITAI_UNKNOWN:
			getGroup()->pushMission(MISSION_SKIP);
			break;

		case UNITAI_ANIMAL:
			AI_animalMove();
			break;

		case UNITAI_SETTLE:
			AI_settleMove();
			break;

		case UNITAI_WORKER:
			if (isBarbarian())
			{
				AI_barbWorkerMove();
			}
			else
			{
				AI_workerMove();
			}
			break;

		case UNITAI_ATTACK:
			if (isBarbarian())
			{
				AI_barbAttackMove();
			}
			else
			{
				AI_attackMove();
			}
			break;

		case UNITAI_ATTACK_CITY:
			// 7.23 Barbaren harmloser
			if (isBarbarian())
			{
				AI_barbAttackMove();
			}
			else
			{
				AI_attackCityMove();
			}
			break;

		case UNITAI_COLLATERAL:
			AI_collateralMove();
			break;

		case UNITAI_PILLAGE:
			// 7.23 Barbaren harmloser
			if (isBarbarian())
			{
				AI_barbAttackMove();
			}
			else
			{
				AI_pillageMove();
			}
			break;

		case UNITAI_RESERVE:
			AI_reserveMove();
			break;

		case UNITAI_COUNTER:
			AI_counterMove();
			break;

		case UNITAI_PARADROP:
			AI_paratrooperMove();
			break;

		case UNITAI_CITY_DEFENSE:
			AI_cityDefenseMove();
			break;

		case UNITAI_CITY_COUNTER:
		case UNITAI_CITY_SPECIAL:
			AI_cityDefenseExtraMove();
			break;

		case UNITAI_EXPLORE:
			AI_exploreMove();
			break;

		case UNITAI_MISSIONARY:
			AI_missionaryMove();
			break;

		case UNITAI_PROPHET:
			AI_prophetMove();
			break;

		case UNITAI_ARTIST:
			AI_artistMove();
			break;

		case UNITAI_SCIENTIST:
			AI_scientistMove();
			break;

		case UNITAI_GENERAL:
			AI_generalMove();
			break;

		case UNITAI_MERCHANT:
			AI_merchantMove();
			break;

		case UNITAI_ENGINEER:
			AI_engineerMove();
			break;

		case UNITAI_SPY:
			AI_spyMove();
			break;

		case UNITAI_ICBM:
			AI_ICBMMove();
			break;

		case UNITAI_WORKER_SEA:
			AI_workerSeaMove();
			break;

		case UNITAI_ATTACK_SEA:
			if (isBarbarian())
			{
				AI_barbAttackSeaMove();
			}
			else
			{
				AI_attackSeaMove();
			}
			break;

		case UNITAI_RESERVE_SEA:
			AI_reserveSeaMove();
			break;

		case UNITAI_ESCORT_SEA:
			AI_escortSeaMove();
			break;

		case UNITAI_EXPLORE_SEA:
			AI_exploreSeaMove();
			break;

		case UNITAI_ASSAULT_SEA:
			AI_assaultSeaMove();
			break;

		case UNITAI_SETTLER_SEA:
			AI_settlerSeaMove();
			break;

		case UNITAI_MISSIONARY_SEA:
			AI_missionarySeaMove();
			break;

		case UNITAI_SPY_SEA:
			AI_spySeaMove();
			break;

		case UNITAI_CARRIER_SEA:
			AI_carrierSeaMove();
			break;

		case UNITAI_MISSILE_CARRIER_SEA:
			AI_missileCarrierSeaMove();
			break;

		case UNITAI_PIRATE_SEA:
			AI_pirateSeaMove();
			break;

		case UNITAI_ATTACK_AIR:
			AI_attackAirMove();
			break;

		case UNITAI_DEFENSE_AIR:
			AI_defenseAirMove();
			break;

		case UNITAI_CARRIER_AIR:
			AI_carrierAirMove();
			break;

		case UNITAI_MISSILE_AIR:
			AI_missileAirMove();
			break;

		case UNITAI_ATTACK_CITY_LEMMING:
			AI_attackCityLemmingMove();
			break;

		default:
			FAssert(false);
			break;
		}
	}

	return false;
}


// 7.23 Barbaren neben einer feindlichen Stadt: geringe Chance auf einen Sturm vor dem Fernangriff.
// Hat in dieser Runde schon einer den Sturm ueberlebt, machen es die meisten nach, siehe CvUnit updateCombat
bool CvUnitAI::AI_barbStorm()
{
	if (!isBarbarian() || isAnimal() || getDomainType() != DOMAIN_LAND || !canAttack() || isMadeAttack() || getTransportUnit() != NULL || plot()->isWater())
	{
		return false;
	}
	if (AI_isCityAIType() || (AI_getUnitAIType() == UNITAI_SETTLE) || (AI_getUnitAIType() == UNITAI_WORKER))
	{
		return false;
	}
	CvSelectionGroup* pGroup = getGroup();
	if (!pGroup->canAllMove())
	{
		return false;
	}
	// eigene Stadt nicht leer zuruecklassen
	CvCity* pHome = plot()->getPlotCity();
	if (pHome != NULL && pHome->getOwnerINLINE() == getOwnerINLINE() && plot()->getNumDefenders(getOwnerINLINE()) <= pGroup->getNumUnits())
	{
		return false;
	}

	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pLoopPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
		CvCity* pCity = (pLoopPlot != NULL) ? pLoopPlot->getPlotCity() : NULL;
		if (pCity == NULL || !AI_potentialEnemy(pCity->getTeam(), pLoopPlot) || !canMoveInto(pLoopPlot, true))
		{
			continue;
		}
		int iOdds = pGroup->AI_attackOdds(pLoopPlot, true);
		// 7.23 nur Einheiten der Barbarenfestungen sind wagemutig, alle anderen zoegern
		bool bFort = (AI_getUnitAIType() == UNITAI_ATTACK_CITY_LEMMING);
		int iChance = bFort ? std::min(60, 10 + iOdds / 2) : std::min(35, 5 + iOdds / 3);
		const char* szReason = "Wagemut";
		if (pLoopPlot->getNumVisibleEnemyDefenders(this) == 0)
		{
			iChance = 100;
			szReason = "keine Verteidiger";
		}
		else if (iOdds >= 70)
		{
			iChance = bFort ? 100 : 60;
			szReason = "gute Siegchance";
		}
		else if (pCity->getBarbStormTurn() == GC.getGameINLINE().getGameTurn())
		{
			iChance = bFort ? 75 : 50;
			szReason = "Nachahmer, ein Angriff war erfolgreich";
		}
		if (GC.getGameINLINE().getSorenRandNum(100, "AI Barbarensturm") < iChance)
		{
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s STURM auf %s: %s, Siegchance %d, Chance auf Sturm %d, Grund: %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(), GC.getUnitInfo(getUnitType()).getType(), iOdds, iChance, szReason);
			}
			pGroup->pushMission(MISSION_MOVE_TO, pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), MOVE_DIRECT_ATTACK);
			return true;
		}
	}
	return false;
}

// 7.23 ist ein Lagerplatz sicher genug? Nur sichtbare Feinde, die staerker sind als der Jaeger auf diesem Feld
// Vorher sperrte jeder Feind im Umkreis 3 der Stadt, auch im Nebel, Pella hatte darum bis Runde 79 kein Lager
static bool PAECampPlotSafe(const CvUnit* pHunter, const CvPlot* pPlot, int iRange)
{
	int iEnemy = 0;
	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pPlot->getX_INLINE(), pPlot->getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot->area() != pPlot->area() || pLoopPlot->isCity() || !pLoopPlot->isVisible(pHunter->getTeam(), false))
			{
				continue;
			}
			CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
			while (pUnitNode != NULL)
			{
				CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
				pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
				if (pLoopUnit != NULL && !pLoopUnit->isAnimal() && pLoopUnit->canAttack() && pLoopUnit->isEnemy(pHunter->getTeam()) && !pLoopUnit->isInvisible(pHunter->getTeam(), false))
				{
					iEnemy += pLoopUnit->currEffectiveStr(NULL, NULL);
				}
			}
		}
	}
	return (iEnemy <= pHunter->currEffectiveStr(pPlot, NULL));
}

// 7.23 bestes Feld fuer das naechste Lager, NULL ohne Feld
CvPlot* CvUnitAI::AI_bestCampPlot(CvCity*& pBestCity) const
{
	static BuildTypes eCamp = (BuildTypes)PAE_INFO_TYPE("BUILD_CAMP");
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvPlot* pBestPlot = NULL;
	pBestCity = NULL;
	int iBestValue = 0;
	int iLoop;
	for (CvCity* pLoopCity = kOwner.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kOwner.nextCity(&iLoop))
	{
		if (pLoopCity->area() != area() || plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()) > 8)
		{
			continue;
		}
		CvCityAI* pCityAI = static_cast<CvCityAI*>(pLoopCity);
		if (pCityAI->AI_countOpenCamps() <= 0)
		{
			continue;
		}
		// Stadt ganz ohne Lager hat Vorrang und wagt mehr
		bool bFirst = (pCityAI->AI_countCamps() == 0);
		for (int iI = 0; iI < NUM_CITY_PLOTS; iI++)
		{
			CvPlot* pLoopPlot = pLoopCity->getCityIndexPlot(iI);
			int iValue = pCityAI->AI_campPlotValue(pLoopPlot);
			if (iValue <= 0)
			{
				continue;
			}
			// schon ohne Weg schlechter als das bisher beste Feld
			iValue *= (bFirst ? 200 : 100);
			iValue /= 2 + plotDistance(getX_INLINE(), getY_INLINE(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE());
			if (iValue <= iBestValue || !canBuild(pLoopPlot, eCamp) || pLoopPlot->isVisibleEnemyUnit(this))
			{
				continue;
			}
			if (kOwner.AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup()) > 0 || !PAECampPlotSafe(this, pLoopPlot, bFirst ? 1 : 2))
			{
				continue;
			}
			int iPathTurns = 0;
			if (!atPlot(pLoopPlot) && (!generatePath(pLoopPlot, 0, true, &iPathTurns) || iPathTurns > 6))
			{
				continue;
			}
			iBestValue = iValue;
			pBestPlot = pLoopPlot;
			pBestCity = pLoopCity;
		}
	}
	return pBestPlot;
}

// 7.24 einzelne Legion der KI baut in einer ruhigen Stadt ein Kastell, begonnenes Kastell zuerst
bool CvUnitAI::AI_legionBuildKastell()
{
	static BuildTypes eKastell = (BuildTypes)PAE_INFO_TYPE("BUILD_KASTELL");
	if (eKastell == NO_BUILD || !m_pUnitInfo->getBuilds(eKastell) || isHuman() || isBarbarian() || AI_getUnitAIType() == UNITAI_WORKER)
	{
		return false;
	}
	CvSelectionGroup* pGroup = getGroup();
	if (pGroup->isAutomated() || pGroup->getNumUnits() != 1 || getTransportUnit() != NULL || !canFight() || getDamage() >= 50)
	{
		return false;
	}
	CvCity* pCity = plot()->getPlotCity();
	if (pCity == NULL || pCity->getOwnerINLINE() != getOwnerINLINE() || pCity->isOccupation())
	{
		return false;
	}
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	TechTypes eTech = (TechTypes)GC.getBuildInfo(eKastell).getTechPrereq();
	if ((eTech != NO_TECH && !GET_TEAM(getTeam()).isHasTech(eTech)) || kOwner.AI_isFinancialTrouble())
	{
		return false;
	}

	// Angreifer nur im Frieden, Verteidiger auch bei einem Krieg der nicht hier stattfindet
	AreaAITypes eAreaAI = area()->getAreaAIType(getTeam());
	bool bAttacker = (AI_getUnitAIType() == UNITAI_ATTACK || AI_getUnitAIType() == UNITAI_ATTACK_CITY || AI_getUnitAIType() == UNITAI_ATTACK_CITY_LEMMING);
	if (eAreaAI == AREAAI_DEFENSIVE || (bAttacker && eAreaAI != AREAAI_NEUTRAL))
	{
		return false;
	}

	// Stadt nicht entbloessen
	CvCityAI* pCityAI = static_cast<CvCityAI*>(pCity);
	if (plot()->getNumDefenders(getOwnerINLINE()) - 1 < pCityAI->AI_minDefenders() || kOwner.AI_getAnyPlotDanger(plot(), 3))
	{
		return false;
	}

	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	int iI;
	for (iI = 0; iI < NUM_CITY_PLOTS; iI++)
	{
		CvPlot* pLoopPlot = pCity->getCityIndexPlot(iI);
		if (iI == CITY_HOME_PLOT || pLoopPlot == NULL || pLoopPlot->getWorkingCity() != pCity || !pLoopPlot->isBeingWorked())
		{
			continue;
		}
		// direkt neben der Stadt waere es ein Belagerungsfeld
		if (pLoopPlot->getBonusType(getTeam()) != NO_BONUS || pLoopPlot->isPAENextToCity(getOwnerINLINE()) || !canBuild(pLoopPlot, eKastell))
		{
			continue;
		}
		if (pLoopPlot->getImprovementType() != NO_IMPROVEMENT && GC.getImprovementInfo(pLoopPlot->getImprovementType()).isActsAsCity())
		{
			continue;
		}
		// Felder mit mehr Nahrung nicht ersetzen
		int iFood = pLoopPlot->getYieldWithBuild(eKastell, YIELD_FOOD, false) - pLoopPlot->getYield(YIELD_FOOD);
		if (iFood < 0)
		{
			continue;
		}
		int iValue = iFood * 10;
		iValue += (pLoopPlot->getYieldWithBuild(eKastell, YIELD_PRODUCTION, false) - pLoopPlot->getYield(YIELD_PRODUCTION)) * 6;
		iValue += (pLoopPlot->getYieldWithBuild(eKastell, YIELD_COMMERCE, false) - pLoopPlot->getYield(YIELD_COMMERCE)) * 4;
		if (iValue <= 0)
		{
			continue;
		}
		if (pLoopPlot->getBuildProgress(eKastell) > 0)
		{
			iValue += 1000;
		}
		if (iValue <= iBestValue || pLoopPlot->isVisibleEnemyUnit(this) || kOwner.AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, pGroup) > 0 || kOwner.AI_getAnyPlotDanger(pLoopPlot, 3))
		{
			continue;
		}
		int iPathTurns;
		if (!generatePath(pLoopPlot, 0, true, &iPathTurns) || iPathTurns > 3)
		{
			continue;
		}
		iBestValue = iValue;
		pBestPlot = pLoopPlot;
	}
	if (pBestPlot == NULL)
	{
		return false;
	}

	// nur eine Legion je Stadt
	int iLoop;
	for (CvUnit* pLoopUnit = kOwner.firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = kOwner.nextUnit(&iLoop))
	{
		if (pLoopUnit != this && pLoopUnit->getUnitInfo().getBuilds(eKastell) && pLoopUnit->getGroup()->AI_getMissionAIType() == MISSIONAI_BUILD)
		{
			CvPlot* pMissionPlot = pLoopUnit->getGroup()->AI_getMissionAIPlot();
			if (pMissionPlot != NULL && pMissionPlot->getWorkingCity() == pCity)
			{
				return false;
			}
		}
	}

	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s KASTELL %s: %s baut auf %d/%d, Grund: ruhige Stadt, %d Verteidiger bleiben, Feldgewinn %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(), m_pUnitInfo->getType(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), plot()->getNumDefenders(getOwnerINLINE()) - 1, iBestValue);
	}
	pGroup->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
	pGroup->pushMission(MISSION_BUILD, eKastell, -1, 0, (pGroup->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);
	return true;
}

// 7.23 Jaeger der KI baut Lager im Stadtradius, begonnene Lager zuerst
bool CvUnitAI::AI_hunterBuildCamp()
{
	static BuildTypes eCamp = (BuildTypes)PAE_INFO_TYPE("BUILD_CAMP");
	if (isHuman() || isBarbarian() || eCamp == NO_BUILD || getDomainType() != DOMAIN_LAND || plot()->isWater())
	{
		return false;
	}
	CvSelectionGroup* pGroup = getGroup();
	if (pGroup->isAutomated() || getTransportUnit() != NULL)
	{
		return false;
	}
	CvCity* pHome = plot()->getPlotCity();
	if (pHome != NULL && pHome->getOwnerINLINE() != getOwnerINLINE())
	{
		pHome = NULL;
	}
	CvCity* pBestCity = NULL;

	// Stadt ohne Lager: Jaeger aus einer Gruppe in der Stadt holen, einer genuegt
	if (pGroup->getNumUnits() > 1)
	{
		if (pHome == NULL || GET_PLAYER(getOwnerINLINE()).getCurrentEra() != 0)
		{
			return false;
		}
		CvCityAI* pHomeAI = static_cast<CvCityAI*>(pHome);
		if (pHomeAI->AI_countOpenCamps() <= 0 || pHomeAI->AI_countCamps() > 0 || plot()->getNumDefenders(getOwnerINLINE()) <= 1)
		{
			return false;
		}
		for (int iI = 0; iI < NUM_CITY_PLOTS; iI++)
		{
			CvPlot* pLoopPlot = pHome->getCityIndexPlot(iI);
			if (pLoopPlot != NULL && GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD) > 0)
			{
				return false;
			}
		}
		for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
		{
			CvUnitAI* pHunter = static_cast<CvUnitAI*>(::getUnit(pNode->m_data));
			if (pHunter == NULL || !pHunter->getUnitInfo().getBuilds(eCamp) || !pHunter->canFight() || !pHunter->canMove() || pHunter->getDamage() >= 50)
			{
				continue;
			}
			if (pHunter->AI_bestCampPlot(pBestCity) != NULL)
			{
				pHunter->joinGroup(NULL);
				pHunter->AI_hunterBuildCamp();
				// war es der Anfuehrer, ist die Gruppe schon eine andere
				return (pHunter == this);
			}
		}
		// die uebrige Gruppe macht normal weiter
		return false;
	}

	if (!m_pUnitInfo->getBuilds(eCamp) || !canFight())
	{
		return false;
	}

	const char* szWait = NULL;
	CvPlot* pBestPlot = NULL;
	if (getDamage() >= 50)
	{
		szWait = "verletzt";
	}
	// letzter Verteidiger bleibt in der Stadt
	else if (pHome != NULL && plot()->getNumDefenders(getOwnerINLINE()) <= 1)
	{
		szWait = "letzter Verteidiger";
	}
	else
	{
		pBestPlot = AI_bestCampPlot(pBestCity);
		if (pBestPlot == NULL)
		{
			szWait = "kein sicheres oder freies Feld";
		}
	}
	if (pBestPlot == NULL)
	{
		if (PAE_AI_LOG_ON(1) && pHome != NULL && GC.getGameINLINE().getGameTurn() % 5 == 0)
		{
			CvCityAI* pHomeAI = static_cast<CvCityAI*>(pHome);
			if (pHomeAI->AI_countOpenCamps() > 0 && pHomeAI->AI_countCamps() == 0 && PAEAILogOncePerTurn(getOwnerINLINE(), plot(), 7))
			{
				PAEAILog("%s LAGER %s: Jaeger wartet, Stadt hat noch kein Lager, Grund: %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pHome->getName().GetCString()).c_str(), szWait);
			}
		}
		return false;
	}
	if (PAE_AI_LOG_ON(1) && (!atPlot(pBestPlot) || pBestPlot->getBuildProgress(eCamp) == 0))
	{
		if (PAEAILogOncePerTurn(getOwnerINLINE(), pBestPlot, 7))
		{
			BonusTypes eBonus = pBestPlot->getBonusType(getTeam());
			CvCityAI* pBestAI = static_cast<CvCityAI*>(pBestCity);
			PAEAILog("%s LAGER %s: Jaeger baut auf %d/%d, %s, %d Lager fertig, noch %d offen, Grund: bestes freies Feld", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pBestCity->getName().GetCString()).c_str(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), (eBonus != NO_BONUS) ? GC.getBonusInfo(eBonus).getType() : "ohne Ressource", pBestAI->AI_countCamps(), pBestAI->AI_countOpenCamps());
		}
	}
	if (!atPlot(pBestPlot))
	{
		pGroup->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
	}
	pGroup->pushMission(MISSION_BUILD, eCamp, -1, 0, (pGroup->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);
	return true;
}


// Returns true if took an action or should wait to move later...
bool CvUnitAI::AI_follow()
{
	if (AI_followBombard())
	{
		return true;
	}

	if (AI_cityAttack(1, 65, true))
	{
		return true;
	}

	if (isEnemy(plot()->getTeam()))
	{
		if (canPillage(plot()))
		{
			getGroup()->pushMission(MISSION_PILLAGE);
			return true;
		}
	}

	if (AI_anyAttack(1, 70, 2, true))
	{
		return true;
	}

	if (isFound())
	{
		if (area()->getBestFoundValue(getOwnerINLINE()) > 0)
		{
			if (AI_foundRange(FOUND_RANGE, true))
			{
				return true;
			}
		}
	}

	return false;
}


// XXX what if a unit gets stuck b/c of it's UnitAIType???
// XXX is this function costing us a lot? (it's recursive...)
void CvUnitAI::AI_upgrade()
{
	PROFILE_FUNC();

	FAssertMsg(!isHuman(), "isHuman did not return false as expected");
	FAssertMsg(AI_getUnitAIType() != NO_UNITAI, "AI_getUnitAIType() is not expected to be equal with NO_UNITAI");

	CvPlayerAI& kPlayer = GET_PLAYER(getOwnerINLINE());
	UnitAITypes eUnitAI = AI_getUnitAIType();
	CvArea* pArea = area();

	// 7.23 Barbaren ruesten nicht auf; veraltete Einheit verlaesst die Stadt und streift umher,
	// wenn die Stadt ohne sie verteidigt ist und keine Gefahr droht
	if (kPlayer.isBarbarian())
	{
		CvCity* pCity = plot()->getPlotCity();
		if (pCity == NULL || pCity->getOwnerINLINE() != getOwnerINLINE() || getDomainType() != DOMAIN_LAND || isAnimal() || !canAttack())
		{
			return;
		}
		if (eUnitAI == UNITAI_PILLAGE || kPlayer.AI_getAnyPlotDanger(plot(), 2, false))
		{
			return;
		}
		UnitTypes eNewer = NO_UNIT;
		CvUnitInfo& kInfo = GC.getUnitInfo(getUnitType());
		for (int iI = 0; iI < GC.getNumUnitClassInfos() && eNewer == NO_UNIT; iI++)
		{
			if (kInfo.getUpgradeUnitClass(iI))
			{
				UnitTypes eLoop = (UnitTypes)GC.getCivilizationInfo(kPlayer.getCivilizationType()).getCivilizationUnits(iI);
				if (eLoop != NO_UNIT && pCity->canTrain(eLoop))
				{
					eNewer = eLoop;
				}
			}
		}
		if (eNewer == NO_UNIT)
		{
			return;
		}
		bool bCityAI = (eUnitAI == UNITAI_CITY_DEFENSE || eUnitAI == UNITAI_CITY_COUNTER || eUnitAI == UNITAI_CITY_SPECIAL);
		if (!pCity->AI_isDefended(bCityAI ? -1 : 0))
		{
			return;
		}
		joinGroup(NULL);
		AI_setUnitAIType(UNITAI_PILLAGE);
		PAEAILog("%s BARBAREN %s veraltet wegen %s, zieht aus %s in die Wildnis", PAEAILogPlayer(getOwnerINLINE()).c_str(), kInfo.getType(), GC.getUnitInfo(eNewer).getType(), PAEAILogName(pCity->getName().GetCString()).c_str());
		return;
	}

	int iCurrentValue = kPlayer.AI_unitValue(getUnitType(), eUnitAI, pArea);

	// 7.23 eine Goldreserve behalten, sonst leert die KI die Kasse und senkt die Forschung;
	// bei Gefahr die Haelfte (Diadochen: Karthago, Griechen und Sinope ruesteten im Krieg bis auf 3 bis 13 Gold auf)
	int iPAEReserve = 0;
	if (!kPlayer.isBarbarian())
	{
		iPAEReserve = kPlayer.getNumCities() * 3 + kPlayer.getTotalPopulation() / 3 + GC.getGameINLINE().getElapsedGameTurns() / 2;
		if (kPlayer.AI_getAnyPlotDanger(plot(), 2, false))
		{
			iPAEReserve /= 2;
		}
	}
	
	for (int iPass = 0; iPass < 2; iPass++)
	{
		int iBestValue = 0;
		UnitTypes eBestUnit = NO_UNIT;

		for (int iI = 0; iI < GC.getNumUnitInfos(); iI++)
		{
			if ((iPass > 0) || GC.getUnitInfo((UnitTypes)iI).getUnitAIType(AI_getUnitAIType()))
			{
				int iNewValue = kPlayer.AI_unitValue(((UnitTypes)iI), eUnitAI, pArea);
				if ((iPass == 0 || iNewValue > 0) && iNewValue > iCurrentValue)
				{
					if (canUpgrade((UnitTypes)iI) && kPlayer.getGold() - upgradePrice((UnitTypes)iI) >= iPAEReserve)
					{
						int iValue = (1 + GC.getGameINLINE().getSorenRandNum(10000, "AI Upgrade"));

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							eBestUnit = ((UnitTypes)iI);
						}
					}
				}
			}
		}

		if (eBestUnit != NO_UNIT)
		{
			upgrade(eBestUnit);
			doDelayedDeath();
			return;
		}
	}
}


void CvUnitAI::AI_promote()
{
	PROFILE_FUNC();

	PromotionTypes eBestPromotion;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	eBestPromotion = NO_PROMOTION;

	for (iI = 0; iI < GC.getNumPromotionInfos(); iI++)
	{
		if (canPromote((PromotionTypes)iI, -1))
		{
			iValue = AI_promotionValue((PromotionTypes)iI);

			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				eBestPromotion = ((PromotionTypes)iI);
			}
		}
	}

	if (eBestPromotion != NO_PROMOTION)
	{
		promote(eBestPromotion, -1);
		AI_promote();
	}
}


int CvUnitAI::AI_groupFirstVal()
{
	switch (AI_getUnitAIType())
	{
	case UNITAI_UNKNOWN:
	case UNITAI_ANIMAL:
		FAssert(false);
		break;

	case UNITAI_SETTLE:
		return 21;
		break;

	case UNITAI_WORKER:
		return 20;
		break;

	case UNITAI_ATTACK:
		if (collateralDamage() > 0)
		{
			return 17;
		}
		else if (withdrawalProbability() > 0)
		{
			return 15;
		}
		else
		{
			return 13;
		}
		break;

	case UNITAI_ATTACK_CITY:
		if (bombardRate() > 0)
		{
			return 19;
		}
		else if (collateralDamage() > 0)
		{
			return 18;
		}
		else if (withdrawalProbability() > 0)
		{
			return 16;
		}
		else
		{
			return 14;
		}
		break;

	case UNITAI_COLLATERAL:
		return 17; // PAE, BTS: 7
		break;

	case UNITAI_PILLAGE:
		return 12;
		break;

	case UNITAI_RESERVE:
		return 6;
		break;

	case UNITAI_COUNTER:
		return 5;
		break;

	case UNITAI_CITY_DEFENSE:
		return 3;
		break;

	case UNITAI_CITY_COUNTER:
		return 2;
		break;

	case UNITAI_CITY_SPECIAL:
		return 1;
		break;

	case UNITAI_PARADROP:
		return 4;
		break;

	case UNITAI_EXPLORE:
		return 8;
		break;

	case UNITAI_MISSIONARY:
		return 10;
		break;

	case UNITAI_PROPHET:
	case UNITAI_ARTIST:
	case UNITAI_SCIENTIST:
	case UNITAI_GENERAL:
	case UNITAI_MERCHANT:
	case UNITAI_ENGINEER:
		return 11;
		break;

	case UNITAI_SPY:
		return 9;
		break;

	case UNITAI_ICBM:
		break;

	case UNITAI_WORKER_SEA:
		return 8;
		break;

	case UNITAI_ATTACK_SEA:
		return 3;
		break;

	case UNITAI_RESERVE_SEA:
		return 2;
		break;

	case UNITAI_ESCORT_SEA:
		return 1;
		break;

	case UNITAI_EXPLORE_SEA:
		return 5;
		break;

	case UNITAI_ASSAULT_SEA:
		return 11;
		break;

	case UNITAI_SETTLER_SEA:
		return 9;
		break;

	case UNITAI_MISSIONARY_SEA:
		return 9;
		break;

	case UNITAI_SPY_SEA:
		return 10;
		break;

	case UNITAI_CARRIER_SEA:
		return 7;
		break;

	case UNITAI_MISSILE_CARRIER_SEA:
		return 6;
		break;

	case UNITAI_PIRATE_SEA:
		return 4;
		break;

	case UNITAI_ATTACK_AIR:
	case UNITAI_DEFENSE_AIR:
	case UNITAI_CARRIER_AIR:
	case UNITAI_MISSILE_AIR:
		break;

	case UNITAI_ATTACK_CITY_LEMMING:
		return 1;
		break;

	default:
		FAssert(false);
		break;
	}

	return 0;
}


int CvUnitAI::AI_groupSecondVal()
{
	return ((getDomainType() == DOMAIN_AIR) ? airBaseCombatStr() : baseCombatStr());
}


// Returns attack odds out of 100 (the higher, the better...)
// Withdrawal odds included in returned value
int CvUnitAI::AI_attackOdds(const CvPlot* pPlot, bool bPotentialEnemy) const
{
	CvUnit* pDefender;
	int iOurStrength;
	int iTheirStrength;
	int iOurFirepower;
	int iTheirFirepower;
	int iBaseOdds;
	int iStrengthFactor;
	int iDamageToUs;
	int iDamageToThem;
	int iNeededRoundsUs;
	int iNeededRoundsThem;
	int iHitLimitThem;

	pDefender = pPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), this, !bPotentialEnemy, bPotentialEnemy);

	if (pDefender == NULL)
	{
		return 100;
	}

	// PAE: Abwehrschuss eines Fernkaempfers vor dem Nahkampf mitrechnen (siehe CvUnit::doDefensiveRangedStrike)
	int iPreDamage = 0;
	getDefensiveRangedStriker(pPlot, pDefender, iPreDamage);
	int iOurHP = std::max(1, currHitPoints() - iPreDamage);

	iOurStrength = ((getDomainType() == DOMAIN_AIR) ? airCurrCombatStr(NULL) : ((maxCombatStr(NULL, NULL) * iOurHP) / maxHitPoints()));
	iOurFirepower = ((getDomainType() == DOMAIN_AIR) ? iOurStrength : ((maxCombatStr(NULL, NULL) + iOurStrength + 1) / 2));

	if (iOurStrength == 0)
	{
		return 1;
	}

	iTheirStrength = pDefender->currCombatStr(pPlot, this);
	iTheirFirepower = pDefender->currFirepower(pPlot, this);


	FAssert((iOurStrength + iTheirStrength) > 0);
	FAssert((iOurFirepower + iTheirFirepower) > 0);

	iBaseOdds = (100 * iOurStrength) / (iOurStrength + iTheirStrength);
	if (iBaseOdds == 0)
	{
		return 1;
	}

	iStrengthFactor = ((iOurFirepower + iTheirFirepower + 1) / 2);

	iDamageToUs = std::max(1,((GC.getDefineINT("COMBAT_DAMAGE") * (iTheirFirepower + iStrengthFactor)) / (iOurFirepower + iStrengthFactor)));
	iDamageToThem = std::max(1,((GC.getDefineINT("COMBAT_DAMAGE") * (iOurFirepower + iStrengthFactor)) / (iTheirFirepower + iStrengthFactor)));

	iHitLimitThem = pDefender->maxHitPoints() - combatLimit();

	iNeededRoundsUs = (std::max(0, pDefender->currHitPoints() - iHitLimitThem) + iDamageToThem - 1 ) / iDamageToThem;
	iNeededRoundsThem = (std::max(0, iOurHP) + iDamageToUs - 1 ) / iDamageToUs;

	if (getDomainType() != DOMAIN_AIR)
	{
		iNeededRoundsUs = std::max(1, iNeededRoundsUs - (iBaseOdds * ((pDefender->immuneToFirstStrikes() ? 0 : (firstStrikes() + chanceFirstStrikes()/2))) / 100));
		iNeededRoundsThem = std::max(1, iNeededRoundsThem - ((100 - iBaseOdds) * ((immuneToFirstStrikes() ? 0 : (pDefender->firstStrikes() + pDefender->chanceFirstStrikes()/2))) / 100));
	}

	int iRoundsDiff = iNeededRoundsUs - iNeededRoundsThem;
	if (iRoundsDiff > 0)
	{
		iTheirStrength *= (1 + iRoundsDiff);
	}
	else
	{
		iOurStrength *= (1 - iRoundsDiff);
	}

	int iOdds = (((iOurStrength * 100) / (iOurStrength + iTheirStrength)));
	iOdds += ((100 - iOdds) * withdrawalProbability()) / 100;
	iOdds += GET_PLAYER(getOwnerINLINE()).AI_getAttackOddsChange();

	// PAE Kampfrunden: der Kampf endet nach getCombatRounds Runden, der Angreifer ueberlebt oft sicher.
	// Die BTS-Rechnung oben (Kampf bis zum Tod) ist dafuer zu vorsichtig. Nur mit PAE-Kampf, nur Landeinheiten.
	if (getDomainType() == DOMAIN_LAND && !GC.getGameINLINE().isOption(GAMEOPTION_NO_PAE_COMBAT))
	{
		// 1. ab 80 % Kampfchance immer angreifen
		if (iOdds >= 80)
		{
			return 99;
		}

		// eigener Stapel: Einheiten auf unserem Feld, die verteidigen koennen; gibt es neben uns eine "starke" (mind. 2/3 unserer Verteidigung)?
		CvPlot* pOurPlot = plot();
		int iOurDefense = currCombatStr(pOurPlot, NULL);
		int iStackDefenders = 0;
		bool bOtherStrong = false;
		for (CLLNode<IDInfo>* pUnitNode = pOurPlot->headUnitNode(); pUnitNode != NULL; pUnitNode = pOurPlot->nextUnitNode(pUnitNode))
		{
			CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
			if (pLoopUnit != NULL && pLoopUnit->getOwnerINLINE() == getOwnerINLINE() && pLoopUnit->canDefend(pOurPlot))
			{
				iStackDefenders++;
				if (pLoopUnit != this && (pLoopUnit->currCombatStr(pOurPlot, NULL) * 3) >= (iOurDefense * 2))
				{
					bOtherStrong = true;
				}
			}
		}
		bool bStack = (iStackDefenders > 1);

		// 2. einzige starke Einheit im Stapel: lieber verteidigen
		if (bStack && !bOtherStrong)
		{
			return 1;
		}

		// 3. ueberlebt die Kampfrunden sicher (Verteidiger trifft mit allen Erstschlaegen und in jeder Runde) und steht im Stapel: immer angreifen
		if (bStack)
		{
			int iRounds = CvUnit::getCombatRounds(const_cast<CvUnitAI*>(this), pDefender, pPlot);
			int iDefenderFirstStrikes = (immuneToFirstStrikes() ? 0 : (pDefender->firstStrikes() + pDefender->chanceFirstStrikes()));
			int iWorstDamage = iDefenderFirstStrikes * (iDamageToUs / 2) + iRounds * iDamageToUs; // wie CvUnit::resolveCombat (Erstschlag = halber Schaden)
			if (iOurHP - iWorstDamage > 0)
			{
				return 99;
			}
		}
	}

	return std::max(1, std::min(iOdds, 99));
}


// Returns true if the unit found a build for this city...
bool CvUnitAI::AI_bestCityBuild(CvCity* pCity, CvPlot** ppBestPlot, BuildTypes* peBestBuild, CvPlot* pIgnorePlot, CvUnit* pUnit)
{
	PROFILE_FUNC();

	BuildTypes eBuild;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	BuildTypes eBestBuild = NO_BUILD;
	CvPlot* pBestPlot = NULL;

	
	for (int iPass = 0; iPass < 2; iPass++)
	{
		for (iI = 0; iI < NUM_CITY_PLOTS; iI++)
		{
			CvPlot* pLoopPlot = plotCity(pCity->getX_INLINE(), pCity->getY_INLINE(), iI);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot != pIgnorePlot)
					{
						if ((pLoopPlot->getImprovementType() == NO_IMPROVEMENT) || !(GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_SAFE_AUTOMATION) && !(pLoopPlot->getImprovementType() == (GC.getDefineINT("RUINS_IMPROVEMENT")))))
						{

							// PAE: KI ignoriert unbewirtschaftete Plots
							// 7.23 ausser Turm neben der Stadt oder im Landesinneren, der wird ersetzt
							if (!pLoopPlot->isBeingWorked() && pLoopPlot->getBonusType(getTeam()) == NO_BONUS && !pLoopPlot->isPAETowerToReplace(getOwnerINLINE()))
							{
								continue;
							}
							// ------

							iValue = pCity->AI_getBestBuildValue(iI);

							if (iValue > iBestValue)
							{
								eBuild = pCity->AI_getBestBuild(iI);
								FAssertMsg(eBuild < GC.getNumBuildInfos(), "Invalid Build");

								if (eBuild != NO_BUILD)
								{
									if (0 == iPass)
									{
										iBestValue = iValue;
										pBestPlot = pLoopPlot;
										eBestBuild = eBuild;
									}
									else if (canBuild(pLoopPlot, eBuild))
									{
										if (!(pLoopPlot->isVisibleEnemyUnit(this)))
										{
											int iPathTurns;
											if (generatePath(pLoopPlot, 0, true, &iPathTurns))
											{
												// XXX take advantage of range (warning... this could lead to some units doing nothing...)
												int iMaxWorkers = 1;
												if (getPathLastNode()->m_iData1 == 0)
												{
													iPathTurns++;
												}
												else if (iPathTurns <= 1)
												{
													iMaxWorkers = AI_calculatePlotWorkersNeeded(pLoopPlot, eBuild);
												}
												if (pUnit != NULL)
												{
													if (pUnit->plot()->isCity() && iPathTurns == 1 && getPathLastNode()->m_iData1 > 0)
													{
														iMaxWorkers += 10;
													}
												}	
												if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup()) < iMaxWorkers)
												{
													//XXX this could be improved greatly by
													//looking at the real build time and other factors
													//when deciding whether to stack.
													iValue /= iPathTurns;

													iBestValue = iValue;
													pBestPlot = pLoopPlot;
													eBestBuild = eBuild;
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		
		if (0 == iPass)
		{
			if (eBestBuild != NO_BUILD)
			{
				FAssert(pBestPlot != NULL);
				int iPathTurns;
				if ((generatePath(pBestPlot, 0, true, &iPathTurns)) && canBuild(pBestPlot, eBestBuild)
					&& !(pBestPlot->isVisibleEnemyUnit(this)))
				{
					int iMaxWorkers = 1;
					if (pUnit != NULL)
					{
						if (pUnit->plot()->isCity())
						{
							iMaxWorkers += 10;
						}
					}	
					if (getPathLastNode()->m_iData1 == 0)
					{
						iPathTurns++;
					}
					else if (iPathTurns <= 1)
					{
						iMaxWorkers = AI_calculatePlotWorkersNeeded(pBestPlot, eBestBuild);
					}
					int iWorkerCount = GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pBestPlot, MISSIONAI_BUILD, getGroup());
					if (iWorkerCount < iMaxWorkers)
					{
						//Good to go.
						break;
					}
				}
				eBestBuild = NO_BUILD;
				iBestValue = 0;
			}			
		}
	}
	
	if (NO_BUILD != eBestBuild)
	{
		FAssert(NULL != pBestPlot);
		if (ppBestPlot != NULL)
		{
			*ppBestPlot = pBestPlot;
		}
		if (peBestBuild != NULL)
		{
			*peBestBuild = eBestBuild;
		}
	}


	return (NO_BUILD != eBestBuild);
}


bool CvUnitAI::AI_isCityAIType() const
{
	return ((AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
		      (AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
					(AI_getUnitAIType() == UNITAI_CITY_SPECIAL) ||
						(AI_getUnitAIType() == UNITAI_RESERVE));
}


int CvUnitAI::AI_getBirthmark() const
{
	return m_iBirthmark;
}


void CvUnitAI::AI_setBirthmark(int iNewValue)
{
	m_iBirthmark = iNewValue;
	if (AI_getUnitAIType() == UNITAI_EXPLORE_SEA)
	{
		if (GC.getGame().circumnavigationAvailable())
		{
			m_iBirthmark -= m_iBirthmark % 4;
			int iExplorerCount = GET_PLAYER(getOwnerINLINE()).AI_getNumAIUnits(UNITAI_EXPLORE_SEA);
			iExplorerCount += getOwnerINLINE() % 4;
			if (GC.getMap().isWrapX())
			{
				if ((iExplorerCount % 2) == 1)
				{
					m_iBirthmark += 1;
				}
			}
			if (GC.getMap().isWrapY())
			{
				if (!GC.getMap().isWrapX())
				{
					iExplorerCount *= 2;
				}
					
				if (((iExplorerCount >> 1) % 2) == 1)
				{
					m_iBirthmark += 2;
				}
			}
		}
	}
}


UnitAITypes CvUnitAI::AI_getUnitAIType() const
{
	return m_eUnitAIType;
}


// XXX make sure this gets called...
void CvUnitAI::AI_setUnitAIType(UnitAITypes eNewValue)
{
	FAssertMsg(eNewValue != NO_UNITAI, "NewValue is not assigned a valid value");

	if (AI_getUnitAIType() != eNewValue)
	{
		area()->changeNumAIUnits(getOwnerINLINE(), AI_getUnitAIType(), -1);
		GET_PLAYER(getOwnerINLINE()).AI_changeNumAIUnits(AI_getUnitAIType(), -1);

		m_eUnitAIType = eNewValue;

		area()->changeNumAIUnits(getOwnerINLINE(), AI_getUnitAIType(), 1);
		GET_PLAYER(getOwnerINLINE()).AI_changeNumAIUnits(AI_getUnitAIType(), 1);

		joinGroup(NULL);
	}
}

int CvUnitAI::AI_sacrificeValue(const CvPlot* pPlot) const
{
    int iValue;
    int iCollateralDamageValue = 0;
    if (pPlot != NULL)
    {
        int iPossibleTargets = std::min((pPlot->getNumVisibleEnemyDefenders(this) - 1), collateralDamageMaxUnits());

        if (iPossibleTargets > 0)
        {
            iCollateralDamageValue = collateralDamage();
            iCollateralDamageValue += std::max(0, iCollateralDamageValue - 100);
            iCollateralDamageValue *= iPossibleTargets;
            iCollateralDamageValue /= 5;
        }
    }

	if (getDomainType() == DOMAIN_AIR) 
	{
		iValue = 128 * (100 + currInterceptionProbability());
		if (m_pUnitInfo->getNukeRange() != -1)
		{
			iValue += 25000;
		}
		iValue /= std::max(1, (1 + m_pUnitInfo->getProductionCost()));
		iValue *= (maxHitPoints() - getDamage());
		iValue /= 100;
	} 
	else 
	{
		iValue  = 128 * (currEffectiveStr(pPlot, ((pPlot == NULL) ? NULL : this)));
		iValue *= (100 + iCollateralDamageValue);
		iValue /= (100 + cityDefenseModifier());
		iValue *= (100 + withdrawalProbability());		
		iValue /= std::max(1, (1 + m_pUnitInfo->getProductionCost()));
		iValue /= (10 + getExperience());

		if (m_pUnitInfo->getCombatLimit() < 100)
		{
			iValue *= 150;
			iValue /= 100;
		}
	}

	// 7.22 Lead From Behind: wertvolle Einheiten wie Generaele, Erfahrene, Heiler seltener opfern
	if (GC.getLFBEnable())
	{
		iValue *= 100;
		iValue /= std::max(1, 100 + 100 * LFBgetRelativeValueRating() * GC.getLFBAdjustNumerator() / GC.getLFBAdjustDenominator());
	}

    return iValue;
}

// Protected Functions...

void CvUnitAI::AI_animalMove()
{
	PAE_PROFILE_SCOPE("Tier AI_animalMove"); // 7.19.2 Zeitmessung
	PROFILE_FUNC();

	if (GC.getGameINLINE().getSorenRandNum(100, "Animal Attack") < GC.getHandicapInfo(GC.getGameINLINE().getHandicapType()).getAnimalAttackProb())
	{
		if (AI_anyAttack(1, 0))
		{
			return;
		}
	}

	// 7.19.2 wilde Tiere grasen jede Runde mit 50 Prozent und bleiben stehen, spart Rechenzeit
	if (isBarbarian() && GC.getGameINLINE().getSorenRandNum(100, "Animal Graze") < 50)
	{
		PAE_PROFILE_COUNT("Tier grast");
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


// 7.23 alle 3 Runden, warum ein Siedler in der Stadt wartet
// 7.23 sichtbare Feinde im Umkreis, die angreifen koennen, ohne Besatzungen von Staedten
static int PAESettlerFieldEnemies(const CvUnit* pUnit, int iRange)
{
	int iCount = 0;
	TeamTypes eTeam = pUnit->getTeam();
	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pUnit->getX_INLINE(), pUnit->getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot->isCity() || pLoopPlot->area() != pUnit->area() || !pLoopPlot->isVisible(eTeam, false))
			{
				continue;
			}
			for (CLLNode<IDInfo>* pNode = pLoopPlot->headUnitNode(); pNode != NULL; pNode = pLoopPlot->nextUnitNode(pNode))
			{
				CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
				if (pLoopUnit != NULL && pLoopUnit->isEnemy(eTeam) && pLoopUnit->canAttack() && !pLoopUnit->isInvisible(eTeam, false))
				{
					iCount++;
				}
			}
		}
	}
	return iCount;
}

// 7.24 Siedler, die in einer Stadt auf Begleitschutz warten: Siedler -> letzte Runde, nicht gespeichert
static std::map<int, int> s_mapPAESettlerNeedsEscort;

bool PAESettlerNeedsEscort(const CvUnit* pUnit)
{
	if (pUnit == NULL || pUnit->isHuman() || pUnit->AI_getUnitAIType() != UNITAI_SETTLE || pUnit->getGroup()->canDefend() || !pUnit->plot()->isCity())
	{
		return false;
	}
	std::map<int, int>::const_iterator it = s_mapPAESettlerNeedsEscort.find(pUnit->getOwnerINLINE() * 1000000 + pUnit->getID());
	return it != s_mapPAESettlerNeedsEscort.end() && GC.getGameINLINE().getGameTurn() - it->second <= 1;
}

static void PAELogSettlerWait(const CvUnit* pUnit, const char* szReason)
{
	// 7.24 Wartegrund Begleitschutz merken, die Stadt baut dann zuerst eine Begleiteinheit
	if (!pUnit->isHuman() && pUnit->plot()->isCity() && !pUnit->getGroup()->canDefend() && strstr(szReason, "Begleitschutz") != NULL)
	{
		s_mapPAESettlerNeedsEscort[pUnit->getOwnerINLINE() * 1000000 + pUnit->getID()] = GC.getGameINLINE().getGameTurn();
	}
	if (PAE_AI_LOG_ON(1) && !pUnit->isHuman() && pUnit->plot()->isCity() && (GC.getGameINLINE().getGameTurn() - pUnit->getGameTurnCreated()) % 3 == 0)
	{
		PAEAILog("%s SIEDLER wartet in %s seit %d Runden, Grund: %s", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(),
			PAEAILogName(pUnit->plot()->getPlotCity()->getName().GetCString()).c_str(), GC.getGameINLINE().getGameTurn() - pUnit->getGameTurnCreated(), szReason);
	}
}

// 7.23 Weg zum Siedlungsplatz: erst nur eigenes oder freies Land, sonst ueber fremdes Land im Frieden, z.B. Engstellen
// bNeedEscort: der fremde Weg nur mit Begleitschutz. Rueckgabe Bewegungsflags, 0 = kein Weg
static int PAESettlePathFlags(const CvUnit* pUnit, const CvPlot* pSite, bool bNeedEscort, int* piPathTurns)
{
	if (pUnit->generatePath(pSite, MOVE_SAFE_TERRITORY, true, piPathTurns))
	{
		return MOVE_SAFE_TERRITORY;
	}
	if (!pUnit->isHuman() && (!bNeedEscort || pUnit->getGroup()->canDefend())
		&& pUnit->generatePath(pSite, MOVE_NO_ENEMY_TERRITORY, true, piPathTurns))
	{
		return MOVE_NO_ENEMY_TERRITORY;
	}
	return 0;
}

// 7.23 kann der Spieler ein Siedlerschiff bauen: ab Eisenzeit, Kuestenstadt, Schiff mit UNITAI_SETTLER_SEA baubar
static bool PAECanTrainSettlerShip(PlayerTypes ePlayer)
{
	CvPlayer& kPlayer = GET_PLAYER(ePlayer);
	if (kPlayer.getCurrentEra() < 2 || kPlayer.countNumCoastalCities() == 0)
	{
		return false;
	}
	for (int iI = 0; iI < GC.getNumUnitClassInfos(); iI++)
	{
		UnitTypes eUnit = (UnitTypes)GC.getCivilizationInfo(kPlayer.getCivilizationType()).getCivilizationUnits(iI);
		if (eUnit != NO_UNIT && GC.getUnitInfo(eUnit).getUnitAIType(UNITAI_SETTLER_SEA) && kPlayer.canTrain(eUnit))
		{
			return true;
		}
	}
	return false;
}

// 7.23 Siedler ohne Schiff: bester freier Platz im Gebiet, auch ausserhalb der Stadtplatz-Liste
// Prueft die 12 wertvollsten Felder auf einen Weg, Wert geteilt durch Wegrunden
// Weg hoechstens 12 Runden, ein schon gewaehltes Ziel bleibt, solange es gueltig ist
static CvPlot* PAESettlerLandSite(const CvUnit* pUnit, bool bNeedEscort, int* piFlags, int* piPathTurns)
{
	CvPlayerAI& kOwner = GET_PLAYER(pUnit->getOwnerINLINE());
	const int iMaxLandTurns = 12;

	CvSelectionGroup* pGroup = pUnit->getGroup();
	CvPlot* pKeep = (pGroup->AI_getMissionAIType() == MISSIONAI_FOUND) ? pGroup->AI_getMissionAIPlot() : NULL;
	if (pKeep != NULL && pKeep->getArea() == pUnit->getArea() && pKeep->getFoundValue(pUnit->getOwnerINLINE()) > 0
		&& pUnit->canFound(pKeep) && !pKeep->isVisibleEnemyUnit(pUnit) && kOwner.AI_plotTargetMissionAIs(pKeep, MISSIONAI_FOUND, pGroup) == 0)
	{
		int iKeepTurns = 0;
		int iKeepFlags = PAESettlePathFlags(pUnit, pKeep, bNeedEscort, &iKeepTurns);
		if (iKeepFlags != 0 && iKeepTurns <= iMaxLandTurns)
		{
			if (piFlags != NULL)
			{
				*piFlags = iKeepFlags;
			}
			if (piPathTurns != NULL)
			{
				*piPathTurns = iKeepTurns;
			}
			return pKeep;
		}
	}
	const int iMaxCand = 12;
	CvPlot* apCand[iMaxCand];
	int aiCandValue[iMaxCand];
	int iNumCand = 0;
	for (int iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);
		if (pLoopPlot->getArea() != pUnit->getArea() || !pLoopPlot->isRevealed(pUnit->getTeam(), false))
		{
			continue;
		}
		int iValue = pLoopPlot->getFoundValue(pUnit->getOwnerINLINE());
		if (iValue <= 0 || (iNumCand == iMaxCand && iValue <= aiCandValue[iMaxCand - 1]))
		{
			continue;
		}
		if (!pUnit->canFound(pLoopPlot) || pLoopPlot->isVisibleEnemyUnit(pUnit) || kOwner.AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_FOUND, pUnit->getGroup()) > 0)
		{
			continue;
		}
		// absteigend einsortieren
		int iPos = (iNumCand < iMaxCand) ? iNumCand++ : iMaxCand - 1;
		while (iPos > 0 && aiCandValue[iPos - 1] < iValue)
		{
			apCand[iPos] = apCand[iPos - 1];
			aiCandValue[iPos] = aiCandValue[iPos - 1];
			iPos--;
		}
		apCand[iPos] = pLoopPlot;
		aiCandValue[iPos] = iValue;
	}

	CvPlot* pBest = NULL;
	int iBestScore = 0;
	for (int iC = 0; iC < iNumCand; iC++)
	{
		int iTurns = 0;
		int iFlags = PAESettlePathFlags(pUnit, apCand[iC], bNeedEscort, &iTurns);
		if (iFlags == 0 || iTurns > iMaxLandTurns)
		{
			continue;
		}
		int iScore = aiCandValue[iC] * 1000 / (iTurns + 1);
		if (iScore > iBestScore)
		{
			iBestScore = iScore;
			pBest = apCand[iC];
			if (piFlags != NULL)
			{
				*piFlags = iFlags;
			}
			if (piPathTurns != NULL)
			{
				*piPathTurns = iTurns;
			}
		}
	}
	return pBest;
}

// 7.23 Siedler geht ueber Land statt auf ein Schiff zu warten: kein Schiff baubar oder schon ueber 10 Runden gewartet
static bool PAESettlerSkipsShip(const CvUnit* pUnit)
{
	return !PAECanTrainSettlerShip(pUnit->getOwnerINLINE()) || GC.getGameINLINE().getGameTurn() - pUnit->getGameTurnCreated() > 10;
}

// 7.23 KI-Log: warum kein Stadtplatz im Gebiet fuer den Siedler taugt
static CvString PAESettlerSiteReason(const CvUnit* pUnit)
{
	CvPlayerAI& kOwner = GET_PLAYER(pUnit->getOwnerINLINE());
	for (int iI = 0; iI < kOwner.AI_getNumCitySites(); iI++)
	{
		CvPlot* pSite = kOwner.AI_getCitySite(iI);
		if (pSite->getArea() != pUnit->getArea())
		{
			continue;
		}
		const char* szWhy = "kein Weg ueber Land";
		if (PAESettlePathFlags(pUnit, pSite, false, NULL) == MOVE_NO_ENEMY_TERRITORY && !pUnit->getGroup()->canDefend())
		{
			szWhy = "Weg durch fremdes Land, wartet auf Begleitschutz";
		}
		if (!pUnit->canFound(pSite))
		{
			szWhy = "Gruenden dort nicht erlaubt";
		}
		else if (pSite->isVisibleEnemyUnit(pUnit))
		{
			szWhy = "Feind auf dem Platz";
		}
		else if (kOwner.AI_plotTargetMissionAIs(pSite, MISSIONAI_FOUND, pUnit->getGroup()) > 0)
		{
			szWhy = "schon vergeben";
		}
		CvString szReason;
		szReason.Format("Siedlungsplatz %d,%d: %s, bleibt in Reserve", pSite->getX_INLINE(), pSite->getY_INLINE(), szWhy);
		return szReason;
	}
	return CvString("Siedlungsplatz nicht erreichbar, bleibt in Reserve");
}

void CvUnitAI::AI_settleMove()
{
	PROFILE_FUNC();

	if (GET_PLAYER(getOwnerINLINE()).getNumCities() == 0)
	{
		if (canFound(plot()))
		{
			getGroup()->pushMission(MISSION_FOUND);
			return;
		}
	}
	
	int iDanger = GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(plot(), 3);

	// 7.23 mit Begleitschutz trotz Gefahr los, wenn im Umkreis 2 kein Feind im Feld steht
	// Besatzungen naher Staedte und Grenzfelder im Krieg zaehlten als Gefahr, Assur wartete 81 Runden, Uruk 75
	// 7.23 auch unterwegs, sonst kehrte der Siedler nach 1 Feld allein um und die Wache blieb draussen (Karthago T139-146)
	bool bIgnoreDanger = false;
	if (iDanger > 0 && !isHuman() && getGroup()->canDefend())
	{
		bIgnoreDanger = (PAESettlerFieldEnemies(this, 2) == 0);
		if (bIgnoreDanger && plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE() && PAE_AI_LOG_ON(1) && (GC.getGameINLINE().getGameTurn() - getGameTurnCreated()) % 3 == 0)
		{
			PAEAILog("%s SIEDLER in %s geht trotz Gefahr los, Grund: %d Feinde nahe der Stadt, keiner im Feld, mit Begleitschutz", PAEAILogPlayer(getOwnerINLINE()).c_str(),
				PAEAILogName(plot()->getPlotCity()->getName().GetCString()).c_str(), iDanger);
		}
	}

	if (iDanger > 0 && !bIgnoreDanger)
	{
		// 7.23 in der verteidigten Stadt bleiben und den Begleitschutz behalten
		if (!isHuman() && plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE() && plot()->getNumDefenders(getOwnerINLINE()) > 0)
		{
			CvString szDanger;
			szDanger.Format("Gefahr, %d Feinde nahe der Stadt, %d im Feld%s", iDanger, PAESettlerFieldEnemies(this, 2), getGroup()->canDefend() ? "" : ", ohne Begleitschutz");
			PAELogSettlerWait(this, szDanger.c_str());
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
		if ((plot()->getOwnerINLINE() == getOwnerINLINE()) || (iDanger > 2))
		{
			// 7.23 mit Begleitschutz kehrt die ganze Gruppe um
			if (isHuman() || !getGroup()->canDefend())
			{
				joinGroup(NULL);
			}
			if (AI_retreatToCity())
			{
				return;
			}
			if (AI_safety())
			{
				return;
			}
			getGroup()->pushMission(MISSION_SKIP);
		}
	}

	// 7.23 Platz neben einer niedergebrannten Stadt zuerst, nur mit Begleitschutz
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvPlot* pRazeSite = kOwner.AI_getRazeSitePlot();
	if (pRazeSite != NULL && (pRazeSite->getArea() != getArea() || kOwner.AI_plotTargetMissionAIs(pRazeSite, MISSIONAI_FOUND, getGroup()) > 0))
	{
		pRazeSite = NULL;
	}
	if (pRazeSite != NULL && canFound(pRazeSite))
	{
		if (atPlot(pRazeSite))
		{
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s SIEDLER gruendet bei %d,%d, Grund: Platz der niedergebrannten Stadt", PAEAILogPlayer(getOwnerINLINE()).c_str(), getX_INLINE(), getY_INLINE());
			}
			getGroup()->pushMission(MISSION_FOUND, -1, -1, 0, false, false, MISSIONAI_FOUND, pRazeSite);
			return;
		}
		int iRazePathTurns = 0;
		if (getGroup()->canDefend() && !pRazeSite->isVisibleEnemyUnit(this) && generatePath(pRazeSite, MOVE_SAFE_TERRITORY, true, &iRazePathTurns))
		{
			CvPlot* pEndTurnPlot = getPathEndTurnPlot();
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s SIEDLER von %d,%d geht zu %d,%d, %d Runden, Grund: Platz der niedergebrannten Stadt", PAEAILogPlayer(getOwnerINLINE()).c_str(), getX_INLINE(), getY_INLINE(), pRazeSite->getX_INLINE(), pRazeSite->getY_INLINE(), iRazePathTurns);
			}
			getGroup()->pushMission(MISSION_MOVE_TO, pEndTurnPlot->getX_INLINE(), pEndTurnPlot->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_FOUND, pRazeSite);
			return;
		}
	}

	int iAreaBestFoundValue = 0;
	int iOtherBestFoundValue = 0;

	for (int iI = 0; iI < GET_PLAYER(getOwnerINLINE()).AI_getNumCitySites(); iI++)
	{
		CvPlot* pCitySitePlot = GET_PLAYER(getOwnerINLINE()).AI_getCitySite(iI);
/************************************************************************************************/
/* UNOFFICIAL_PATCH                       01/10/09                                jdog5000      */
/*                                                                                              */
/* Bugfix, settler AI                                                                           */
/************************************************************************************************/
/* original bts code
		if (pCitySitePlot->getArea() == getArea())
*/
		// Only count city sites we can get to
		// 7.23 auch ueber fremdes Land im Frieden, sonst wartet der Siedler ewig auf ein Schiff
		if ((pCitySitePlot->getArea() == getArea() || canMoveAllTerrain()) && PAESettlePathFlags(this, pCitySitePlot, false, NULL) != 0)
/************************************************************************************************/
/* UNOFFICIAL_PATCH                        END                                                  */
/************************************************************************************************/
		{
			if (plot() == pCitySitePlot)
			{
				if (canFound(plot()))
				{
					getGroup()->pushMission(MISSION_FOUND);
					return;
				}
			}
			iAreaBestFoundValue = std::max(iAreaBestFoundValue, pCitySitePlot->getFoundValue(getOwnerINLINE()));

		}
		else
		{
			iOtherBestFoundValue = std::max(iOtherBestFoundValue, pCitySitePlot->getFoundValue(getOwnerINLINE()));
		}
	}
	
	// 7.23 Reserve-Siedler wartet in der Stadt, bis die Zielstadt faellt oder Begleitschutz da ist
	if (iAreaBestFoundValue == 0 && getTransportUnit() == NULL && (pRazeSite != NULL || kOwner.AI_isReserveSettlerWait(getArea())))
	{
		if (plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			PAELogSettlerWait(this, (pRazeSite == NULL) ? "in Reserve fuer den Barbarenzug" : (getGroup()->canDefend() ? "kein Weg zum Platz der niedergebrannten Stadt" : "kein Begleitschutz"));
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
		if (AI_retreatToCity())
		{
			return;
		}
	}

	if ((iAreaBestFoundValue == 0) && (iOtherBestFoundValue == 0))
	{
		// 7.23 kein Platz: der Siedler bleibt als Reserve in der Stadt und wird nicht mehr aufgeloest
		// ausser es gibt ohne Schiff einen freien Platz ueber Land
		if (!isHuman() && getTransportUnit() == NULL && !(PAESettlerSkipsShip(this) && PAESettlerLandSite(this, false, NULL, NULL) != NULL))
		{
			if (!plot()->isCity() || plot()->getOwnerINLINE() != getOwnerINLINE())
			{
				if (AI_retreatToCity())
				{
					return;
				}
			}
			PAELogSettlerWait(this, "kein Siedlungsplatz, bleibt in Reserve");
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
		// 7.23 KI-Siedler auf dem Weg ueber Land nicht aufloesen
		if (isHuman() && (GC.getGame().getGameTurn() - getGameTurnCreated()) > 20)
		{
			if (NULL != getTransportUnit())
			{
				getTransportUnit()->unloadAll();
			}

			if (NULL == getTransportUnit())
			{
				//may seem wasteful, but settlers confuse the AI.
				scrap();
				return;
			}
		}
	}
	
	if ((iOtherBestFoundValue * 100) > (iAreaBestFoundValue * 110))
	{
		if (plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, NO_UNITAI, -1, -1, -1, 0, MOVE_SAFE_TERRITORY))
			{
				return;
			}
		}
	}
	
	if ((iAreaBestFoundValue > 0) && plot()->isBestAdjacentFound(getOwnerINLINE()))
	{
		if (canFound(plot()))
		{
			getGroup()->pushMission(MISSION_FOUND);
			return;
		}
	}

	if (!GC.getGameINLINE().isOption(GAMEOPTION_ALWAYS_PEACE) && !GC.getGameINLINE().isOption(GAMEOPTION_AGGRESSIVE_AI) && !getGroup()->canDefend())
	{
		PAELogSettlerWait(this, "kein Begleitschutz"); // 7.23
		if (AI_retreatToCity())
		{
			return;
		}
	}

	if (plot()->isCity() && (plot()->getOwnerINLINE() == getOwnerINLINE()))
	{
		if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot())) 
			&& (GC.getGameINLINE().getMaxCityElimination() > 0))
		{
			if (getGroup()->getNumUnits() < 3)
			{
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
		}
	}

	if (iAreaBestFoundValue > 0)
	{
		if (AI_found())
		{
			return;
		}
	}

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, NO_UNITAI, -1, -1, -1, 0, MOVE_NO_ENEMY_TERRITORY))
		{
			return;
		}
	}

	// 7.23 kein Schiff: mit Begleitschutz ueber Land zum besten freien Platz im Gebiet, auch durch fremdes Land im Frieden
	if (!isHuman() && iAreaBestFoundValue == 0 && getTransportUnit() == NULL && PAESettlerSkipsShip(this))
	{
		int iLandFlags = 0;
		int iLandTurns = 0;
		CvPlot* pLandSite = getGroup()->canDefend() ? PAESettlerLandSite(this, true, &iLandFlags, &iLandTurns) : NULL;
		if (pLandSite != NULL)
		{
			if (atPlot(pLandSite))
			{
				if (PAE_AI_LOG_ON(1))
				{
					PAEAILog("%s SIEDLER gruendet bei %d,%d, Grund: kein Schiff, Platz ueber Land", PAEAILogPlayer(getOwnerINLINE()).c_str(), getX_INLINE(), getY_INLINE());
				}
				getGroup()->pushMission(MISSION_FOUND, -1, -1, 0, false, false, MISSIONAI_FOUND, pLandSite);
				return;
			}
			if (generatePath(pLandSite, iLandFlags, true, &iLandTurns))
			{
				CvPlot* pEndTurnPlot = getPathEndTurnPlot();
				if (PAE_AI_LOG_ON(1))
				{
					PAEAILog("%s SIEDLER von %d,%d geht zu %d,%d, %d Runden, Grund: kein Schiff, Platz ueber Land%s", PAEAILogPlayer(getOwnerINLINE()).c_str(), getX_INLINE(), getY_INLINE(), pLandSite->getX_INLINE(), pLandSite->getY_INLINE(), iLandTurns, (iLandFlags == MOVE_NO_ENEMY_TERRITORY) ? " durch fremdes Land" : "");
				}
				getGroup()->pushMission(MISSION_MOVE_TO, pEndTurnPlot->getX_INLINE(), pEndTurnPlot->getY_INLINE(), iLandFlags, false, false, MISSIONAI_FOUND, pLandSite);
				return;
			}
		}
		else if (!getGroup()->canDefend() && plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE() && PAESettlerLandSite(this, false, NULL, NULL) != NULL)
		{
			PAELogSettlerWait(this, "kein Schiff, Platz ueber Land, wartet auf Begleitschutz");
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
	}

	// 7.23
	PAELogSettlerWait(this, (iAreaBestFoundValue > 0) ? PAESettlerSiteReason(this).c_str() : ((GET_PLAYER(getOwnerINLINE()).getCurrentEra() < 2) ? "kein Siedlungsplatz im Gebiet, Schiffe erst ab Eisenzeit" : "kein Siedlungsplatz im Gebiet, wartet auf ein Schiff"));
	if (!isHuman() && getTransportUnit() == NULL && plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}
	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


// 7.23 Barbaren: ein Bautrupp je Stadt, er baut nur im Umkreis dieser Stadt, weitere Bautrupps warten in der Stadt
void CvUnitAI::AI_barbWorkerMove()
{
	PROFILE_FUNC();

	CvCity* pCity = PAEBarbHomeCity(this);
	if (pCity == NULL)
	{
		if (!AI_retreatToCity() && !AI_safety())
		{
			getGroup()->pushMission(MISSION_SKIP);
		}
		return;
	}

	if (!getGroup()->canDefend() && GET_PLAYER(getOwnerINLINE()).AI_isPlotThreatened(plot(), 2))
	{
		if (AI_retreatToCity())
		{
			return;
		}
	}

	CvUnit* pWorker = PAEBarbCityWorker(pCity);
	if (pWorker == NULL || pWorker == this)
	{
		if (AI_improveCity(pCity))
		{
			return;
		}
	}

	if (!atPlot(pCity->plot()) && generatePath(pCity->plot()))
	{
		getGroup()->pushMission(MISSION_MOVE_TO, pCity->getX_INLINE(), pCity->getY_INLINE());
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
}


void CvUnitAI::AI_workerMove()
{
	PROFILE_FUNC();
	
	CvCity* pCity;
	bool bCanRoute;
	bool bNextCity;

	bCanRoute = canBuildRoute();
	bNextCity = false;

	// XXX could be trouble...
	if (plot()->getOwnerINLINE() != getOwnerINLINE())
	{
		if (AI_retreatToCity())
		{
			return;
		}
	}

	// PAE: disabled (weiter unten aktiv)
	/*
	if (!isHuman())
	{
		if (plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, 2, -1, -1, 0, MOVE_SAFE_TERRITORY))
			{
				return;
			}
		}
	}
	*/

	if (!(getGroup()->canDefend()))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_isPlotThreatened(plot(), 2))
		{
			if (AI_retreatToCity()) // XXX maybe not do this??? could be working productively somewhere else...
			{
				return;
			}
		}
	}

	if (bCanRoute)
	{
		if (plot()->getOwnerINLINE() == getOwnerINLINE()) // XXX team???
		{
			BonusTypes eNonObsoleteBonus = plot()->getNonObsoleteBonusType(getTeam());
			if (NO_BONUS != eNonObsoleteBonus)
			{
				if (!(plot()->isConnectedToCapital()))
				{
					ImprovementTypes eImprovement = plot()->getImprovementType();
					if (NO_IMPROVEMENT != eImprovement && GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus))
					{
						if (AI_connectPlot(plot()))
						{
							return;
						}
					}
				}
			}
		}
	}

	CvPlot* pBestBonusPlot = NULL;
	BuildTypes eBestBonusBuild = NO_BUILD;
	int iBestBonusValue = 0; 

	if (AI_improveBonus(25, &pBestBonusPlot, &eBestBonusBuild, &iBestBonusValue))
	{
		return;
	}

	// BTS: if (bCanRoute && !isBarbarian())
		// PAE:
	if (bCanRoute)
	{
		if (AI_connectCity())
		{
			return;
		}
	}

	pCity = NULL;

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		pCity = plot()->getPlotCity();
		if (pCity == NULL)
		{
			pCity = plot()->getWorkingCity();
		}
	}

//	if (pCity != NULL)
//	{
//		bool bMoreBuilds = false;
//		for (iI = 0; iI < NUM_CITY_PLOTS; iI++)
//		{
//			CvPlot* pLoopPlot = plotCity(getX_INLINE(), getY_INLINE(), iI);
//			if ((iI != CITY_HOME_PLOT) && (pLoopPlot != NULL))
//			{
//				if (pLoopPlot->getWorkingCity() == pCity)
//				{
//					if (pLoopPlot->isBeingWorked())
//					{
//						if (pLoopPlot->getImprovementType() == NO_IMPROVEMENT)
//						{
//							if (pCity->AI_getBestBuildValue(iI) > 0)
//							{
//								ImprovementTypes eImprovement;
//								eImprovement = (ImprovementTypes)GC.getBuildInfo((BuildTypes)pCity->AI_getBestBuild(iI)).getImprovement();
//								if (eImprovement != NO_IMPROVEMENT)
//								{
//									bMoreBuilds = true;
//									break;
//								}
//							}
//						}
//					}
//				}
//			}
//		}
//		
//		if (bMoreBuilds)
//		{
//			if (AI_improveCity(pCity))
//			{
//				return;
//			}
//		}
//	}
	if (pCity != NULL)
	{
		if ((pCity->AI_getWorkersNeeded() > 0) && (plot()->isCity() || (pCity->AI_getWorkersNeeded() < ((1 + pCity->AI_getWorkersHave() * 2) / 3))))
		{
			if (AI_improveCity(pCity))
			{
				return;
			}
		}
	}

	if (AI_improveLocalPlot(2, pCity))
	{
		return;
	}

	bool bBuildFort = false;

	if (GC.getGame().getSorenRandNum(5, "AI Worker build Fort with Priority"))
	{
		bool bCanal = ((100 * area()->getNumCities()) / std::max(1, GC.getGame().getNumCities()) < 85);
		CvPlayerAI& kPlayer = GET_PLAYER(getOwnerINLINE());
		bool bAirbase = false;
		// PAE: disabled
		//bAirbase = (kPlayer.AI_totalUnitAIs(UNITAI_PARADROP) || kPlayer.AI_totalUnitAIs(UNITAI_ATTACK_AIR) || kPlayer.AI_totalUnitAIs(UNITAI_MISSILE_AIR));
		
		if (bCanal || bAirbase)
		{
			if (AI_fortTerritory(bCanal, bAirbase))
			{
				return;
			}
		}
		bBuildFort = true;
	}


	// PAE: disabled (kommt oben schon vor mit !isBarbarian)
	/*
	if (bCanRoute && isBarbarian())
	{
		if (AI_connectCity())
		{
			return;
		}
	}
	*/

	if ((pCity == NULL) || (pCity->AI_getWorkersNeeded() == 0) || ((pCity->AI_getWorkersHave() > (pCity->AI_getWorkersNeeded() + 1))))
	{
		if ((pBestBonusPlot != NULL) && (iBestBonusValue >= 15))
		{
			if (AI_improvePlot(pBestBonusPlot, eBestBonusBuild))
			{
				return;
			}
		}

//		if (pCity == NULL)
//		{
//			pCity = GC.getMapINLINE().findCity(getX_INLINE(), getY_INLINE(), getOwnerINLINE()); // XXX do team???
//		}

		if (AI_nextCityToImprove(pCity))
		{
			return;
		}

		bNextCity = true;
	}

	if (pBestBonusPlot != NULL)
	{
		if (AI_improvePlot(pBestBonusPlot, eBestBonusBuild))
		{
			return;
		}
	}

	if (pCity != NULL)
	{
		if (AI_improveCity(pCity))
		{
			return;
		}
	}

	if (!bNextCity)
	{
		if (AI_nextCityToImprove(pCity))
		{
			return;
		}
	}

	// BTS:
	/*
	if (bCanRoute)
	{
		if (AI_routeTerritory(true))
		{
			return;
		}

		if (AI_connectBonus(false))
		{
			return;
		}

		if (AI_routeCity())
		{
			return;
		}
	}
	*/
	// PAE:
	if (bCanRoute)
	{
		if (AI_connectBonus(false))
		{
			return;
		}
	}

	if (AI_irrigateTerritory())
	{
		return;
	}

	if (!bBuildFort)
	{
		bool bCanal = ((100 * area()->getNumCities()) / std::max(1, GC.getGame().getNumCities()) < 85);
		CvPlayerAI& kPlayer = GET_PLAYER(getOwnerINLINE());
		bool bAirbase = false;
		bAirbase = (kPlayer.AI_totalUnitAIs(UNITAI_PARADROP) || kPlayer.AI_totalUnitAIs(UNITAI_ATTACK_AIR) || kPlayer.AI_totalUnitAIs(UNITAI_MISSILE_AIR));
		
		if (bCanal || bAirbase)
		{
			if (AI_fortTerritory(bCanal, bAirbase))
			{
				return;
			}
		}
	}

	// PAE: disabled
	/*
	if (bCanRoute)
	{
		if (AI_routeTerritory())
		{
			return;
		}
	}
	*/


	if (!isHuman() || (isAutomated() && GET_TEAM(getTeam()).getAtWarCount(true) == 0))
	{
		// PAE: disabled
		/*
		if (!isHuman() || (getGameTurnCreated() < GC.getGame().getGameTurn()))
		{
			if (AI_nextCityToImproveAirlift())
			{
				return;
			}
		}
		*/
		if (!isHuman())
		{
			if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, NO_UNITAI, -1, -1, -1, -1, MOVE_SAFE_TERRITORY))
			{
				return;
			}
		}
	}

	if (AI_improveLocalPlot(3, NULL))
	{
		return;
	}

	if (!(isHuman()) && (AI_getUnitAIType() == UNITAI_WORKER))
	{
		if (GC.getGameINLINE().getElapsedGameTurns() > 10)
		{
			// 7.24 gleiche Grenze wie beim Bauen, vorher baute die Stadt jede Runde nach
			CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
			int iWorkers = kOwner.AI_totalAreaUnitAIs(area(), UNITAI_WORKER);
			int iMaxWorkers = kOwner.AI_maxWorkers(area());
			if (area()->getCitiesPerPlayer(getOwnerINLINE()) == 0)
			{
				iWorkers = kOwner.AI_totalUnitAIs(UNITAI_WORKER);
				iMaxWorkers = kOwner.getNumCities();
			}
			if (iWorkers > iMaxWorkers)
			{
				if (kOwner.calculateUnitCost() > 0)
				{
					if (PAE_AI_LOG_ON(1))
					{
						PAEAILog("%s BAUTRUPP %s bei %d,%d aufgeloest, Grund: ohne Arbeit, %d Bautrupps, hoechstens %d", PAEAILogPlayer(getOwnerINLINE()).c_str(),
							GC.getUnitInfo(getUnitType()).getType(), getX_INLINE(), getY_INLINE(), iWorkers, iMaxWorkers);
					}
					scrap();
					return;
				}
			}
		}
	}

	if (AI_retreatToCity(false, true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_barbAttackMove()
{
	PROFILE_FUNC();

	if (AI_guardCity(false, true, 1))
	{
		return;
	}

	if (plot()->isGoody() && !isAnimal())
	{
		if (plot()->plotCount(PUF_isUnitAIType, UNITAI_ATTACK, -1, getOwnerINLINE()) < 2) // PAE < 2, BTS: == 1
		{
			// PAE: MISSION_FORTIFY, BTS: MISSION_SKIP
			//getGroup()->pushMission(MISSION_SKIP); // BTS
			getGroup()->pushMission(canFortify(plot()) ? MISSION_FORTIFY : MISSION_SKIP); // PAE: FORTIFY, sonst SKIP
			return;
		}
	}

	// 7.23 Barbaren aus Staedten und der Wildnis ziehen nicht mehr gezielt gegen Staedte und pluendern nicht mehr weit weg.
	// Das machen nur noch die Einheiten der Barbarenfestungen mit UNITAI_ATTACK_CITY_LEMMING
	if (AI_anyAttack(1, 45))
	{
		return;
	}

	if (GC.getGameINLINE().getSorenRandNum(2, "AI Barb") == 0)
	{
		if (AI_pillageRange(GC.getGameINLINE().isOption(GAMEOPTION_RAGING_BARBARIANS) ? 4 : 3))
		{
			return;
		}
	}

	if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, NO_UNITAI, -1, -1, -1, -1, MOVE_SAFE_TERRITORY, 1))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (AI_guardCity(false, true, 2))
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_attackMove()
{
	PROFILE_FUNC();
	bool bDanger = (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 3));
	{
		PROFILE("CvUnitAI::AI_attackMove() 1");

		if (AI_guardCity(true))
		{
			return;
		}

		if (AI_heal(30, 1))
		{
			return;
		}

		// 7.23 einzelne Angreifer schliessen sich dem Barbarenzug an, bis der Stapel plus 2 erreicht ist
		// 7.23 in einer Stadt ohne andere Wache bleiben, Hallstatt fiel so an einen Barbarenkrieger
		if (PAELeaveCityGuard(this))
		{
			return;
		}
		if (!isBarbarian() && getGroup()->getNumUnits() == 1 && canAttack())
		{
			CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
			CvCity* pBarbTarget = kOwner.AI_getBarbCampaignTarget();
			if (pBarbTarget != NULL && pBarbTarget->area() == area() && kOwner.AI_barbCampaignAreaBlocked(area()) == NULL)
			{
				if (kOwner.AI_countAreaCityAttackers(area(), NULL) < kOwner.AI_getBarbCampaignStack() + 2)
				{
					if (PAE_AI_LOG_ON(2))
					{
						PAEAILog("%s BARBARENZUG %s bei %d,%d wird Stadtangreifer gegen %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getX_INLINE(), getY_INLINE(), PAEAILogName(pBarbTarget->getName().GetCString()).c_str());
					}
					AI_setUnitAIType(UNITAI_ATTACK_CITY);
					AI_attackCityMove();
					return;
				}
			}
		}
		
		if (!bDanger)
		{
			if (AI_group(UNITAI_SETTLE, 1, -1, -1, false, false, false, 3, true))
			{
				return;
			}

			if (AI_group(UNITAI_SETTLE, 2, -1, -1, false, false, false, 3, true))
			{
				return;
			}
		}

		if (AI_guardCityAirlift())
		{
			return;
		}

		if (AI_guardCity(false, true, 1))
		{
			return;
		}

		//join any city attacks in progress
		if (plot()->getOwnerINLINE() != getOwnerINLINE())
		{
			if (AI_groupMergeRange(UNITAI_ATTACK_CITY, 1, true, true))
			{
				return;
			}
		}

		// 7.24 Angriffsstapel reagieren auch auf bedrohte eigene Staedte und teilen sich dafuer
		if (getGroup()->getNumUnits() >= 2 && AI_reactToThreat())
		{
			return;
		}

		AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
		if (plot()->isCity())
		{
			if (plot()->getOwnerINLINE() == getOwnerINLINE())
			{
				if ((eAreaAIType == AREAAI_ASSAULT) || (eAreaAIType == AREAAI_ASSAULT_ASSIST))
				{
					if (AI_offensiveAirlift())
					{
						return;
					}
				}
			}
		}

		if (bDanger)
		{
			if (AI_cityAttack(1, 55))
			{
				return;
			}

			if (AI_anyAttack(1, 65))
			{
				return;
			}

			if (collateralDamage() > 0)
			{
				if (AI_anyAttack(1, 45, 3))
				{
					return;
				}
			}
		}

		if (!noDefensiveBonus())
		{
			if (AI_guardCity(false, false))
			{
				return;
			}
		}
		
		if (!bDanger)
		{
			if (plot()->getOwnerINLINE() == getOwnerINLINE())
			{
				if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, 3, -1, -1, -1, MOVE_SAFE_TERRITORY, 3))
				{
					return;
				}

				if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, NO_UNITAI, -1, 2, -1, -1, MOVE_SAFE_TERRITORY, 4))
				{
					return;
				}

				if (GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_GROUP) > 0)
				{
					getGroup()->pushMission(MISSION_SKIP);
					return;
				}
			}
		}
		
		if (bDanger)
		{
			if (AI_pillageRange(1, 20))
			{
				return;
			}

			if (AI_cityAttack(1, 35))
			{
				return;
			}

			if (AI_anyAttack(1, 45))
			{
				return;
			}

			if (AI_pillageRange(3, 20))
			{
				return;
			}
			
			if (AI_choke(1))
			{
				return;
			}
		}

		if (AI_goody(3))
		{
			return;
		}

		if (AI_anyAttack(1, 70))
		{
			return;
		}
	}

	{
		PROFILE("CvUnitAI::AI_attackMove() 2");

		if (bDanger)
		{
			if (AI_cityAttack(4, 30))
			{
				return;
			}

			if (AI_anyAttack(2, 40))
			{
				return;
			}
		}

		if (!isEnemy(plot()->getTeam()))
		{
			if (AI_heal())
			{
				return;
			}
		}

		if ((GET_PLAYER(getOwnerINLINE()).AI_getNumAIUnits(UNITAI_CITY_DEFENSE) > 0) || (GET_TEAM(getTeam()).getAtWarCount(true) > 0))
		{
				if (AI_group(UNITAI_ATTACK_CITY, /*iMaxGroup*/ 1, /*iMaxOwnUnitAI*/ 1, -1, true, true, true, /*iMaxPath*/ 5))
				{
					return;
				}

			if (AI_group(UNITAI_ATTACK, /*iMaxGroup*/ 1, /*iMaxOwnUnitAI*/ 1, -1, true, true, false, /*iMaxPath*/ 4))
			{
				return;
			}
			
			if ((getMoves() > 1) && GET_PLAYER(getOwnerINLINE()).AI_isDoStrategy(AI_STRATEGY_FASTMOVERS))
			{
				if (AI_group(UNITAI_ATTACK, /*iMaxGroup*/ 4, /*iMaxOwnUnitAI*/ 1, -1, true, false, false, /*iMaxPath*/ 3))
				{
					return;
				}
			}
		}

		if (area()->getAreaAIType(getTeam()) != AREAAI_OFFENSIVE)
		{
			if (area()->getCitiesPerPlayer(BARBARIAN_PLAYER) > 0)
			{
				if (AI_targetBarbCity())
				{
					return;
				}
			}
		}
		else
		{
			if (getGroup()->getNumUnits() > 1)
			{
				if (AI_targetCity())
				{
					return;
				}
			}
		}

		if (AI_guardCity(false, true, 3))
		{
			return;
		}

		if ((GET_PLAYER(getOwnerINLINE()).getNumCities() > 1) && (getGroup()->getNumUnits() == 1))
		{
			if (area()->getAreaAIType(getTeam()) != AREAAI_DEFENSIVE)
			{
				if (area()->getNumUnrevealedTiles(getTeam()) > 0)
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_areaMissionAIs(area(), MISSIONAI_EXPLORE, getGroup()) < (GET_PLAYER(getOwnerINLINE()).AI_neededExplorers(area()) + 1))
					{
						if (AI_exploreRange(3))
						{
							return;
						}

						if (AI_explore())
						{
							return;
						}
					}
				}
			}
		}

		if (AI_protect(35))
		{
			return;
		}

		if (AI_offensiveAirlift())
		{
			return;
		}

		if (AI_defend())
		{
			return;
		}

		if (AI_travelToUpgradeCity())
		{
			return;
		}

		if (AI_patrol())
		{
			return;
		}

		if (AI_retreatToCity())
		{
			return;
		}

		if (AI_safety())
		{
			return;
		}
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_paratrooperMove()
{
	PROFILE_FUNC();

	{
		PROFILE("CvUnitAI::AI_paratrooperMove()");
		bool bHostile = (plot()->isOwned() && isPotentialEnemy(plot()->getTeam()));
		if (!bHostile)
		{
			if (AI_guardCity(true))
			{
				return;
			}
			
			if (plot()->getTeam() == getTeam())
			{
				if (plot()->isCity())
				{
					if (AI_heal(30, 1))
					{
						return;
					}
				}
				
				AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
				bool bLandWar = ((eAreaAIType == AREAAI_OFFENSIVE) || (eAreaAIType == AREAAI_DEFENSIVE) || (eAreaAIType == AREAAI_MASSING));		
				if (!bLandWar)
				{
					if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, NO_UNITAI, -1, -1, -1, 0, MOVE_SAFE_TERRITORY, 4))
					{
						return;
					}
				}
			}

			if (AI_guardCity(false, true, 1))
			{
				return;
			}
		}

		if (AI_cityAttack(1, 45))
		{
			return;
		}
		
		if (AI_anyAttack(1, 55))
		{
			return;
		}
		
		if (!bHostile)
		{
			if (AI_paradrop(getDropRange()))
			{
				return;
			}
		
			if (AI_offensiveAirlift())
			{
				return;
			}
		
			if (AI_moveToStagingCity())
			{
				return;
			}
			
			if (AI_guardFort(true))
			{
				return;
			}
	
			if (AI_guardCityAirlift())
			{
				return;
			}
		}

		if (collateralDamage() > 0)
		{
			if (AI_anyAttack(1, 45, 3))
			{
				return;
			}
		}

		if (AI_pillageRange(1, 15))
		{
			return;
		}
		
		if (bHostile)
		{
			if (AI_choke(1))
			{
				return;
			}
		}
		
		if (AI_heal())
		{
			return;
		}

		if (AI_retreatToCity())
		{
			return;
		}

		if (AI_protect(35))
		{
			return;
		}

		if (AI_safety())
		{
			return;
		}
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


// 7.23 Stadt haelt auch ohne diese Gruppe: genug andere Verteidiger, staerker als die Feinde im Umkreis 2
// Stadtangreifer zaehlen nur, wenn sie einzeln als Wache stehen, die uebrigen ziehen selbst weiter
static bool PAECityHoldsWithout(const CvUnit* pUnit)
{
	CvPlot* pPlot = pUnit->plot();
	CvCity* pCity = pPlot->getPlotCity();
	if (pCity == NULL || pCity->getOwnerINLINE() != pUnit->getOwnerINLINE())
	{
		return false;
	}
	int iCount = 0;
	int iStrength = 0;
	for (CLLNode<IDInfo>* pNode = pPlot->headUnitNode(); pNode != NULL; pNode = pPlot->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		if (pLoopUnit == NULL || pLoopUnit->getOwnerINLINE() != pUnit->getOwnerINLINE() || pLoopUnit->getGroup() == pUnit->getGroup() || !pLoopUnit->canDefend())
		{
			continue;
		}
		if (pLoopUnit->AI_getUnitAIType() == UNITAI_ATTACK_CITY && (pLoopUnit->getGroup()->getNumUnits() > 1 || pLoopUnit->getGroup()->AI_getMissionAIType() != MISSIONAI_GUARD_CITY))
		{
			continue;
		}
		iCount++;
		iStrength += pLoopUnit->currEffectiveStr(pPlot, NULL);
	}
	if (iCount < std::max(2, std::min(3, pCity->AI_minDefenders())))
	{
		return false;
	}
	return (GET_PLAYER(pUnit->getOwnerINLINE()).AI_getEnemyPlotStrength(pPlot, 2, false, false) <= iStrength);
}

// 7.23 Rundenlimit vor der Zielstadt des Barbarenzugs: zurueck in die Sammelstadt, voll heilen, dann neu anruecken
// Sumer stand mit Pausen von T82 bis T296 vor Amoriter, Lydien ab T29 vor Wilusa
static const int PAE_BARB_FRONT_LIMIT = 10;

static bool PAEBarbFrontWithdraw(CvUnit* pUnit, CvCity* pTarget, CvCity* pStaging, int iFront)
{
	CvPlayerAI& kOwner = GET_PLAYER(pUnit->getOwnerINLINE());
	CvPlot* pDest = pStaging->plot();
	// 7.23 waere die Stadt mit dem Stapel voll, aufs Sammelfeld daneben, die volle Stadt kostet jede Runde 30 Prozent
	if (PAECitySupplyCheckTurn(pStaging) && PAECitySupplyUnits(pStaging) + pUnit->getGroup()->getNumUnits() > PAECitySupplyLimit(pStaging))
	{
		pDest = PAECityGatherPlot(pStaging);
	}
	int iPathTurns = 0;
	if (!pUnit->generatePath(pDest, 0, true, &iPathTurns))
	{
		return false;
	}
	if (PAE_AI_LOG_ON(1))
	{
		if (kOwner.AI_isBarbFullHeal())
		{
			PAEAILog("%s BARBARENZUG Stapel %d Einheiten zieht von %s ab nach %s, %d Runden, Grund: Hauptstapel heilt voll", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(), pUnit->getGroup()->getNumUnits(),
				PAEAILogName(pTarget->getName().GetCString()).c_str(), PAEAILogName(pStaging->getName().GetCString()).c_str(), iPathTurns);
		}
		else
		{
			PAEAILog("%s BARBARENZUG Stapel %d Einheiten zieht nach %d Runden von %s ab nach %s, %d Runden, Grund: Rundenlimit %d, voll heilen und neu anruecken", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(), pUnit->getGroup()->getNumUnits(),
				iFront, PAEAILogName(pTarget->getName().GetCString()).c_str(), PAEAILogName(pStaging->getName().GetCString()).c_str(), iPathTurns, PAE_BARB_FRONT_LIMIT);
		}
	}
	if (!kOwner.AI_isBarbFullHeal())
	{
		kOwner.AI_noteBarbFail(pTarget); // 7.23
	}
	kOwner.AI_setBarbFrontStart(-1);
	kOwner.AI_setBarbFullHeal(true);
	kOwner.AI_setBarbSiegeTurn(-1);
	pUnit->getGroup()->pushMission(MISSION_MOVE_TO, pDest->getX_INLINE(), pDest->getY_INLINE());
	return true;
}

// 7.23 Heilen an einer eigenen Stadt mit Versorgungslimit: die am schwersten Verletzten in die Stadt, so viele die
// Versorgung zulaesst, der Rest auf das sicherste Feld daneben (beste Verteidigung, kein staerkerer Feind). Jede Runde
// tauschen: Geheilte gehen hinaus, Verletzte von draussen hinein. Germanen T334: Verletzte zogen aus der eroberten
// Stadt 3 Runden weit zum Heilen, Angeln und Daenen fielen an die Barbaren. false: nicht an der Stadt
// 7.23 Heildauer je Stadt und Notbremse: Besitzer und Stadtfeld -> erste/letzte Runde bzw. Runde/Aufrufe, nicht im Spielstand
static std::map<std::pair<int, int>, std::pair<int, int> > s_mapPAEBarbHealStreak;
static std::map<std::pair<int, int>, std::pair<int, int> > s_mapPAEBarbHealCalls;
#define PAE_BARB_HEAL_TURNS 10

// 7.23 Runden, die der Zug schon ohne Unterbrechung an dieser Stadt heilt; bNote zaehlt diese Runde mit
static int PAEBarbHealTurns(PlayerTypes eOwner, const CvPlot* pCityPlot, bool bNote)
{
	int iTurn = GC.getGameINLINE().getGameTurn();
	std::pair<int, int> key((int)eOwner, GC.getMapINLINE().plotNumINLINE(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()));
	std::map<std::pair<int, int>, std::pair<int, int> >::iterator it = s_mapPAEBarbHealStreak.find(key);
	if (it == s_mapPAEBarbHealStreak.end() || it->second.second < iTurn - 1)
	{
		if (bNote)
		{
			s_mapPAEBarbHealStreak[key] = std::make_pair(iTurn, iTurn);
		}
		return 0;
	}
	if (bNote)
	{
		it->second.second = iTurn;
	}
	return iTurn - it->second.first;
}

// 7.23 heilen, wenn moeglich, als Aktivitaet: so tritt kein anderer Stapel bei (AI_allowGroup), sonst SKIP
static void PAEPushHealOrSkip(CvSelectionGroup* pGroup)
{
	if (pGroup->canStartMission(MISSION_HEAL, -1, -1))
	{
		pGroup->pushMission(MISSION_HEAL);
	}
	else
	{
		pGroup->pushMission(MISSION_SKIP);
	}
}

// 7.23 Einheiten bilden eine neue Gruppe, der erste ist Kopf; NULL bei leerer Liste
static CvUnit* PAEFormGroup(std::vector<CvUnit*>& apUnits)
{
	CvUnit* pNewHead = NULL;
	for (int i = 0; i < (int)apUnits.size(); i++)
	{
		if (pNewHead == NULL)
		{
			apUnits[i]->joinGroup(NULL);
			pNewHead = apUnits[i];
		}
		else
		{
			apUnits[i]->joinGroup(pNewHead->getGroup());
		}
	}
	return pNewHead;
}

static bool PAEBarbHealAtCity(CvUnit* pHead, CvCity* pHome, int iLimitPercent)
{
	CvSelectionGroup* pGroup = pHead->getGroup();
	PlayerTypes eOwner = pHead->getOwnerINLINE();
	CvPlot* pCityPlot = pHome->plot();
	bool bInside = pHead->atPlot(pCityPlot);
	if (!bInside && plotDistance(pHead->getX_INLINE(), pHead->getY_INLINE(), pHome->getX_INLINE(), pHome->getY_INLINE()) > 1)
	{
		return false;
	}
	int iTurn = GC.getGameINLINE().getGameTurn();

	// 7.23 Notbremse gegen Endlosrunden: hoechstens 30 Aufrufe je Stadt und Runde
	std::pair<int, int>& kCalls = s_mapPAEBarbHealCalls[std::make_pair((int)eOwner, GC.getMapINLINE().plotNumINLINE(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()))];
	if (kCalls.first != iTurn)
	{
		kCalls.first = iTurn;
		kCalls.second = 0;
	}
	if (++kCalls.second > 30)
	{
		if (PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(eOwner, pCityPlot, 11))
		{
			PAEAILog("%s BARBARENZUG heilt bei %s: Schleife erkannt, Zug beendet", PAEAILogPlayer(eOwner).c_str(), PAEAILogName(pHome->getName().GetCString()).c_str());
		}
		for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
		{
			CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
			if (pLoopUnit != NULL)
			{
				pLoopUnit->finishMoves();
			}
		}
		pGroup->pushMission(MISSION_SKIP);
		return true;
	}

	// 7.23 Einteilung: Verletzte heilen, Geheilte gehen einzeln zum Zug, Stadtwachen gehoeren nicht dazu,
	// Sanitaeter bleiben bei den Verletzten. Persien T390-430: 44 Einheiten neben Hadramaut, Garnison mit
	// Versorgungsschaden trat dem Stapel bei, der Zug wartete 50 Runden auf den ganzen Stapel
	std::vector<std::pair<int, CvUnit*> > aHurt;
	std::vector<CvUnit*> apFit;
	std::vector<CvUnit*> apForeign;
	std::vector<CvUnit*> apHealer;
	int iGroupSupply = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		if (pLoopUnit == NULL)
		{
			continue;
		}
		if (pLoopUnit->AI_isCityAIType())
		{
			apForeign.push_back(pLoopUnit);
			continue;
		}
		if (pLoopUnit->isMilitaryHappiness())
		{
			iGroupSupply++;
		}
		if (pLoopUnit->getDamage() * 100 > pLoopUnit->maxHitPoints() * iLimitPercent)
		{
			aHurt.push_back(std::make_pair(pLoopUnit->getDamage(), pLoopUnit));
		}
		else if (pLoopUnit->getSameTileHeal() > 0 || pLoopUnit->getAdjacentTileHeal() > 0)
		{
			apHealer.push_back(pLoopUnit);
		}
		else
		{
			apFit.push_back(pLoopUnit);
		}
	}
	if (aHurt.empty())
	{
		return false;
	}
	int iHealTurns = PAEBarbHealTurns(eOwner, pCityPlot, true);

	// in die Stadt nur so viele, wie die Versorgung zulaesst; ueber dem Limit verteilt Python je Runde 30 Schaden
	std::sort(aHurt.begin(), aHurt.end(), std::greater<std::pair<int, CvUnit*> >());
	int iLimit = PAECitySupplyLimit(pHome);
	int iFree = iLimit - (PAECitySupplyUnits(pHome) - (bInside ? iGroupSupply : 0));
	// 7.23 beim Heilen jede Runde auf das Limit achten, sonst heilt der Stapel nie aus
	// Iberer heilten 68 Runden bei Bastetani, Versorgung bis 17 von 5
	std::vector<CvUnit*> apIn;
	std::vector<CvUnit*> apOut;
	for (int i = 0; i < (int)aHurt.size(); i++)
	{
		CvUnit* pLoopUnit = aHurt[i].second;
		if (!pLoopUnit->isMilitaryHappiness())
		{
			apIn.push_back(pLoopUnit);
		}
		else if (iFree > 0)
		{
			apIn.push_back(pLoopUnit);
			iFree--;
		}
		else
		{
			apOut.push_back(pLoopUnit);
		}
	}

	// Feld draussen: sicher nur ohne staerkeren Feind daneben, sonst alle in die Stadt
	CvPlot* pOut = PAECityGatherPlot(pHome);
	if (!apOut.empty())
	{
		bool bSafe = (pOut != pCityPlot);
		if (bSafe)
		{
			int iOutStr = 0;
			for (int i = 0; i < (int)apOut.size(); i++)
			{
				iOutStr += apOut[i]->currEffectiveStr(pOut, NULL);
			}
			bSafe = (GET_PLAYER(eOwner).AI_getEnemyPlotStrength(pOut, 1, false, false) * 130 <= iOutStr * 100);
		}
		if (!bSafe)
		{
			apIn.insert(apIn.end(), apOut.begin(), apOut.end());
			apOut.clear();
		}
	}
	// Sanitaeter zum groesseren Teil
	if (apOut.size() >= apIn.size())
	{
		apOut.insert(apOut.end(), apHealer.begin(), apHealer.end());
	}
	else
	{
		apIn.insert(apIn.end(), apHealer.begin(), apHealer.end());
	}

	// Geheilte sammeln beim Zug: Sammelfeld der Sammelstadt
	CvCity* pStaging = GET_PLAYER(eOwner).AI_getBarbCampaignStaging();
	CvPlot* pFitDest = (pStaging != NULL) ? PAECityGatherPlot(pStaging) : pOut;

	if (PAE_AI_LOG_ON(2) && PAEAILogOncePerTurn(eOwner, pCityPlot, 10))
	{
		PAEAILog("%s BARBARENZUG heilt bei %s: %d in der Stadt, %d auf %d,%d, Versorgung %d von %d, Gruppe %s, %d geheilt zum Zug nach %d,%d, %d Wachen abgegeben, seit %d Runden, Heilgrenze %d", PAEAILogPlayer(eOwner).c_str(), PAEAILogName(pHome->getName().GetCString()).c_str(),
			(int)apIn.size(), (int)apOut.size(), pOut->getX_INLINE(), pOut->getY_INLINE(), PAECitySupplyUnits(pHome), iLimit, bInside ? "drinnen" : "draussen",
			(int)apFit.size(), pFitDest->getX_INLINE(), pFitDest->getY_INLINE(), (int)apForeign.size(), iHealTurns, iLimitPercent);
	}

	bool bWasForceSeparate = pGroup->AI_isForceSeparate();

	// Stadtwachen einzeln frei, sie folgen wieder ihrer eigenen KI
	for (int i = 0; i < (int)apForeign.size(); i++)
	{
		apForeign[i]->joinGroup(NULL);
	}
	// Geheilte als eigene Gruppe zum Zug; am Ziel ohne Befehl, dann entscheidet die normale KI
	// Der Heilstapel heilt als Aktivitaet, deshalb treten sie ihm nicht wieder bei
	CvUnit* pFitHead = PAEFormGroup(apFit);
	if (pFitHead != NULL && !pFitHead->atPlot(pFitDest) && pFitHead->canMove() && pFitHead->generatePath(pFitDest, 0, true))
	{
		pFitHead->getGroup()->pushMission(MISSION_MOVE_TO, pFitDest->getX_INLINE(), pFitDest->getY_INLINE());
	}

	// wer den Platz wechselt, bildet eine eigene Gruppe
	std::vector<CvUnit*>& apMove = bInside ? apOut : apIn;
	CvPlot* pMoveTo = bInside ? pOut : pCityPlot;
	CvPlot* pStay = bInside ? pCityPlot : pOut;
	CvSelectionGroup* pRest = NULL;
	if (pGroup->getNumUnits() > 0 && (int)apMove.size() == pGroup->getNumUnits())
	{
		pRest = pGroup; // alle wechseln
	}
	else if (!apMove.empty())
	{
		CvUnit* pNewHead = PAEFormGroup(apMove);
		if (pNewHead->atPlot(pMoveTo) || !pNewHead->canMove() || !pNewHead->generatePath(pMoveTo, 0, true))
		{
			PAEPushHealOrSkip(pNewHead->getGroup());
		}
		else
		{
			pNewHead->getGroup()->pushMission(MISSION_MOVE_TO, pMoveTo->getX_INLINE(), pMoveTo->getY_INLINE());
		}
	}
	if (!bWasForceSeparate && pGroup->getNumUnits() > 0)
	{
		static_cast<CvSelectionGroupAI*>(pGroup)->AI_clearForceSeparate();
	}
	// der Rest bleibt bzw. geht auf sein Feld
	if (pGroup->getNumUnits() > 0)
	{
		CvPlot* pRestPlot = (pRest != NULL) ? pMoveTo : pStay;
		CvUnit* pRestHead = pGroup->getHeadUnit();
		if (pRestHead == NULL || pRestHead->atPlot(pRestPlot) || !pRestHead->canMove() || !pRestHead->generatePath(pRestPlot, 0, true))
		{
			PAEPushHealOrSkip(pGroup);
		}
		else
		{
			pGroup->pushMission(MISSION_MOVE_TO, pRestPlot->getX_INLINE(), pRestPlot->getY_INLINE());
		}
	}
	return true;
}

// 7.23 Barbarenzug: verletzter Stapel geht zur Sammelstadt zurueck und heilt dort, auf Feindgebiet heilt er nicht
// Bibracte stand 95 Runden mit bis zu 21 Verletzten vor Skythen. Volle Stadt: auf dem Feld daneben heilen
bool CvUnitAI::AI_barbCampaignHeal()
{
	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND)
	{
		return false;
	}
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvCity* pTarget = kOwner.AI_getBarbCampaignTarget();
	CvCity* pCity = kOwner.AI_getBarbCampaignStaging();
	if (pTarget == NULL || pCity == NULL || pTarget->area() != area() || kOwner.AI_barbCampaignAreaBlocked(area()) != NULL)
	{
		return false;
	}

	CvSelectionGroup* pGroup = getGroup();
	bool bNearTarget = (plotDistance(getX_INLINE(), getY_INLINE(), pTarget->getX_INLINE(), pTarget->getY_INLINE()) <= 1);
	// 7.23 in oder neben einer anderen eigenen Stadt (etwa frisch erobert) dort heilen statt in der Sammelstadt
	if (!bNearTarget && plot()->getOwnerINLINE() == getOwnerINLINE() && plotDistance(getX_INLINE(), getY_INLINE(), pCity->getX_INLINE(), pCity->getY_INLINE()) > 1)
	{
		CvCity* pNear = NULL;
		if (plot()->isCity())
		{
			pNear = plot()->getPlotCity();
		}
		for (int iDir = 0; iDir < NUM_DIRECTION_TYPES && pNear == NULL; iDir++)
		{
			CvPlot* pAdj = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
			if (pAdj != NULL && pAdj->isCity() && pAdj->getOwnerINLINE() == getOwnerINLINE() && pAdj->area() == area())
			{
				pNear = pAdj->getPlotCity();
			}
		}
		if (pNear != NULL && pNear->getOwnerINLINE() == getOwnerINLINE())
		{
			pCity = pNear;
		}
	}
	bool bInCity = atPlot(pCity->plot());
	bool bBeside = (!bInCity && !bNearTarget && plot()->getOwnerINLINE() == getOwnerINLINE()
		&& plotDistance(getX_INLINE(), getY_INLINE(), pCity->getX_INLINE(), pCity->getY_INLINE()) <= 1);

	// abziehen ab 30 Prozent Schaden, zu Hause bleiben bis unter 15 Prozent
	// 7.23 nach dem Rundenlimit zu Hause voll heilen
	// 7.23 nach 10 Runden Heilen an derselben Stadt reichen 30 Prozent, der Zug geht mit den Gesunden weiter
	bool bLongHeal = (bInCity || bBeside) && PAEBarbHealTurns(getOwnerINLINE(), pCity->plot(), false) >= PAE_BARB_HEAL_TURNS;
	bool bFullHeal = (bInCity || bBeside) && kOwner.AI_isBarbFullHeal() && !bLongHeal;
	int iLimitPercent = (bInCity || bBeside) ? (bLongHeal ? 30 : (bFullHeal ? 0 : 15)) : 30;
	int iAttackers = 0;
	int iHurt = 0;
	int iMilitary = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		if (pLoopUnit == NULL)
		{
			continue;
		}
		if (pLoopUnit->isMilitaryHappiness())
		{
			iMilitary++;
		}
		if (pLoopUnit->canAttack())
		{
			iAttackers++;
			if (pLoopUnit->getDamage() * 100 > pLoopUnit->maxHitPoints() * iLimitPercent)
			{
				iHurt++;
			}
		}
	}
	if (bFullHeal ? (iHurt == 0) : (iHurt * 2 <= iAttackers))
	{
		return false;
	}

	// vor der Stadt: lohnt der Sturm trotzdem, dann nicht abziehen
	if (bNearTarget)
	{
		if (PAEisRoundCombat())
		{
			int iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath;
			PAEStackAssault(pGroup, pTarget->plot(), getOwnerINLINE(), iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath);
			if (iDefHP <= 0 || PAEStackShouldStorm(iExpDamage, iDefHP, iHeal, iMaxDeath, iAttackers, pTarget->plot()->getNumVisibleEnemyDefenders(this)))
			{
				return false;
			}
			// 7.23 Einnahme berechnet oder Verteidiger unter halber Kraft: bleiben, sonst heilen sie waehrend des Heilwegs voll
			// Pikten zogen viermal von Caledonier ab, jedes Mal 2 bis 4 Runden Heilweg
			int iCapUsed = 0, iCapDeath = 0;
			bool bCapture = PAEStackCaptureSim(pGroup, pTarget->plot(), getOwnerINLINE(), 60, iCapUsed, iCapDeath);
			// 7.23 halbe Kraft nur, solange die Verteidiger-TP von Runde zu Runde sinken
			int iPrevHP = -1;
			bool bFalling = PAECityDefendersFalling(pTarget->plot(), getOwnerINLINE(), iPrevHP);
			if (bCapture || (bFalling && PAECityDefendersHalf(pTarget->plot(), getOwnerINLINE())))
			{
				if (PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(getOwnerINLINE(), pTarget->plot(), 8))
				{
					PAEAILog("%s BARBARENZUG Stapel %d Einheiten bleibt vor %s trotz %d von %d Verletzten, Grund: %s, Verteidiger-TP %d, Vorrunde %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), pGroup->getNumUnits(),
						PAEAILogName(pTarget->getName().GetCString()).c_str(), iHurt, iAttackers, bCapture ? "Einnahme berechnet" : "Verteidiger unter halber Kraft und sinkend", iDefHP, iPrevHP);
				}
				return false;
			}
			if (!bFalling && PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(getOwnerINLINE(), pTarget->plot(), 8))
			{
				PAEAILog("%s BARBARENZUG Stapel %d Einheiten vor %s: Verteidiger heilen, TP %d nach %d in der Vorrunde, Stapel heilt", PAEAILogPlayer(getOwnerINLINE()).c_str(), pGroup->getNumUnits(),
					PAEAILogName(pTarget->getName().GetCString()).c_str(), iDefHP, iPrevHP);
			}
		}
		else if (pGroup->AI_attackOdds(pTarget->plot(), true) >= 40)
		{
			return false;
		}
	}

	// 7.23 an der Stadt: Verletzte hinein nach Versorgung, der Rest auf das sichere Feld daneben, tauschen
	if ((bInCity || bBeside) && PAEBarbHealAtCity(this, pCity, iLimitPercent))
	{
		return true;
	}

	// Stadt, wenn sie die Gruppe versorgen kann, sonst das Feld daneben, wenn dort kein staerkerer Feind droht
	CvPlot* pDest = pCity->plot();
	if (PAECitySupplyUnits(pCity) + (bInCity ? 0 : iMilitary) > PAECitySupplyLimit(pCity)) // 7.23 beim Heilen immer
	{
		CvPlot* pBeside = bBeside ? plot() : PAECityGatherPlot(pCity);
		if (pBeside != NULL && kOwner.AI_getEnemyPlotStrength(pBeside, 1, false, false) * 130 <= pGroup->AI_sumStrength(NULL, DOMAIN_LAND) * 100
			&& (!bInCity || PAECityHoldsWithout(this)))
		{
			pDest = pBeside;
		}
	}

	if (atPlot(pDest))
	{
		pGroup->pushMission(MISSION_SKIP);
		return true;
	}

	int iPathTurns;
	if (!generatePath(pDest, 0, true, &iPathTurns) || iPathTurns > 8)
	{
		return false;
	}
	if (PAE_AI_LOG_ON((bInCity || bBeside) ? 2 : 1))
	{
		PAEAILog("%s BARBARENZUG Stapel %d Einheiten bei %d,%d geht zum Heilen nach %d,%d bei %s, %d Runden, Ziel %s, Grund: %d von %d Angreifern verletzt", PAEAILogPlayer(getOwnerINLINE()).c_str(), pGroup->getNumUnits(),
			getX_INLINE(), getY_INLINE(), pDest->getX_INLINE(), pDest->getY_INLINE(), PAEAILogName(pCity->getName().GetCString()).c_str(), iPathTurns, PAEAILogName(pTarget->getName().GetCString()).c_str(), iHurt, iAttackers);
	}
	int iTargetID = pTarget->getID();
	pGroup->pushMission(MISSION_MOVE_TO, pDest->getX_INLINE(), pDest->getY_INLINE());

	// Abzug von der Stadt: beim naechsten Mal mit groesserem Stapel, nach dem vierten Abzug Ziel 10 Runden sperren
	if (bNearTarget && iAttackers >= 3)
	{
		kOwner.AI_setBarbFrontStart(-1); // 7.23 Rundenlimit zaehlt nach dem Heilen neu
		kOwner.AI_noteBarbFail(pTarget); // 7.23 Zielwert sinkt
		if (kOwner.AI_getBarbStackExtra() < 6)
		{
			kOwner.AI_setBarbSiegeTurn(-1);
			kOwner.AI_raiseBarbStack(2);
		}
		else
		{
			kOwner.AI_blacklistBarbCity(iTargetID, 10);
		}
	}
	return true;
}

// 7.23 KI-Log: voller Stapel des Barbarenzugs blieb nach der Entscheidung auf seinem Feld, einmal je Runde
// Nur mit Feld und Spieler rechnen, die Gruppe kann nach dem Befehl schon aufgeloest sein
static void PAELogBarbStall(PlayerTypes eOwner, CvPlot* pFrom, int iBefore, const CvString& szStack, const char* szReason)
{
	if (iBefore <= 0 || pFrom->plotCount(PUF_isUnitAIType, UNITAI_ATTACK_CITY, -1, eOwner) < iBefore)
	{
		return;
	}
	if (PAEAILogOncePerTurn(eOwner, pFrom, 5))
	{
		PAEAILog("%s BARBARENZUG Stapel steht: %s, Grund: %s", PAEAILogPlayer(eOwner).c_str(), szStack.c_str(), szReason);
	}
}

// 7.23 Weg zu mindestens einem Feld neben der Stadt, ohne ihn kann kein Zug dorthin
// Patras sammelte 54 Runden gegen Chalydon jenseits des Golfs
static bool PAEHasPathToCity(const CvUnit* pUnit, const CvCity* pCity)
{
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdjacent = plotDirection(pCity->getX_INLINE(), pCity->getY_INLINE(), (DirectionTypes)iDir);
		if (pAdjacent != NULL && !pAdjacent->isVisibleEnemyUnit(pUnit) && (pUnit->atPlot(pAdjacent) || pUnit->generatePath(pAdjacent, 0, true)))
		{
			return true;
		}
	}
	return false;
}

void CvUnitAI::AI_attackCityMove()
{
	PROFILE_FUNC();

	bool bIgnoreFaster = false;
	if (GET_PLAYER(getOwnerINLINE()).AI_isDoStrategy(AI_STRATEGY_FASTMOVERS))
	{
		if (area()->getAreaAIType(getTeam()) != AREAAI_ASSAULT)
		{
			bIgnoreFaster = true;
		}
	}

	// 7.23 eigene Stadt nie ganz leer zuruecklassen
	if (PAELeaveCityGuard(this))
	{
		return;
	}

	// 7.23 Barbarenzug: in der Sammelstadt zuerst heilen, bei voller Stadt daneben
	if (plot()->isCity() && AI_barbCampaignHeal())
	{
		return;
	}

	// 7.23 beim Barbarenzug regelt AI_barbCampaignHeal die Heilung. AI_heal holte den Stapel wegen kleiner Schaeden
	// vom Nachbarfeld in die volle Stadt zurueck, dort verlor er 30 Prozent, Rom alle 4 Runden hin und her
	bool bBarbCampaign = false;
	if (!isHuman() && !isBarbarian() && GET_PLAYER(getOwnerINLINE()).AI_barbCampaignAreaBlocked(area()) == NULL)
	{
		CvCity* pHealTarget = GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignTarget();
		bBarbCampaign = (pHealTarget != NULL && GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignStaging() != NULL && pHealTarget->area() == area());
	}
	bool bFullCity = (bBarbCampaign && plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE()
		&& PAECitySupplyUnits(plot()->getPlotCity()) > PAECitySupplyLimit(plot()->getPlotCity())); // 7.23 beim Heilen immer

	// force heal if we in our own city and damaged
	// can we remove this or call AI_heal here?
	if (!bFullCity && (getGroup()->getNumUnits() == 1) && (getDamage() > 0) &&
        plot()->getOwnerINLINE() == getOwnerINLINE() && plot()->isCity())
    {
        getGroup()->pushMission(MISSION_HEAL);
		return;
    }

    AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
    bool bLandWar = !isBarbarian() && ((eAreaAIType == AREAAI_OFFENSIVE) || (eAreaAIType == AREAAI_DEFENSIVE) || (eAreaAIType == AREAAI_MASSING));

	if (plot()->isCity())
	{
		if ((GC.getGame().getGameTurn() - plot()->getPlotCity()->getGameTurnAcquired()) <= 1)
		{
			CvSelectionGroup* pOldGroup = getGroup();

			pOldGroup->AI_seperateNonAI(UNITAI_ATTACK_CITY);

			if (pOldGroup != getGroup())
			{
				return;
			}
		}

		if (plot()->getOwnerINLINE() == getOwnerINLINE())
		{
		    if ((eAreaAIType == AREAAI_ASSAULT) || (eAreaAIType == AREAAI_ASSAULT_ASSIST))
		    {
		        if (AI_offensiveAirlift())
		        {
		            return;
		        }
		    }
		}
	}

	// 7.23 beim Barbarenzug nicht als Wache haengen bleiben, wenn die Stadt auch so haelt
	// AI_guardCity verlangte je Barbar im Umkreis 2 einen Verteidiger mehr und hielt so die Angreifer einzeln fest
	bool bLeaveGuard = false;
	if (!isHuman() && !isBarbarian() && plot()->isCity() && GET_PLAYER(getOwnerINLINE()).AI_barbCampaignAreaBlocked(area()) == NULL)
	{
		CvCity* pCampaignTarget = GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignTarget();
		bLeaveGuard = (pCampaignTarget != NULL && pCampaignTarget->area() == area() && PAECityHoldsWithout(this));
	}

	// 7.23 KI-Log: Ausgangslage fuer stehende Stapel, nur vor dem ersten Schritt der Runde
	PlayerTypes eStallOwner = getOwnerINLINE();
	CvPlot* pStallPlot = plot();
	int iStallBefore = 0;
	CvString szStall;
	if (PAE_AI_LOG_ON(1) && !isHuman() && !isBarbarian() && getMoves() == 0 && GET_PLAYER(eStallOwner).AI_barbCampaignAreaBlocked(area()) == NULL)
	{
		CvCity* pStallTarget = GET_PLAYER(eStallOwner).AI_getBarbCampaignTarget();
		int iStallUnits = PAEGroupAttackers(getGroup());
		int iStallNeeded = GET_PLAYER(eStallOwner).AI_getBarbDepartStack();
		if (pStallTarget != NULL && pStallTarget->area() == area() && iStallUnits >= iStallNeeded
			&& plotDistance(getX_INLINE(), getY_INLINE(), pStallTarget->getX_INLINE(), pStallTarget->getY_INLINE()) > 1)
		{
			iStallBefore = pStallPlot->plotCount(PUF_isUnitAIType, UNITAI_ATTACK_CITY, -1, eStallOwner);
			szStall.Format("%d Einheiten bei %d,%d gegen %s bei %d,%d, noetig %d", iStallUnits, getX_INLINE(), getY_INLINE(),
				PAEAILogName(pStallTarget->getName().GetCString()).c_str(), pStallTarget->getX_INLINE(), pStallTarget->getY_INLINE(), iStallNeeded);
		}
	}

	if (!bLeaveGuard && AI_guardCity(false, false, 1))
	{
		PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "bewacht die Stadt");
		return;
	}

	if (AI_groupMergeRange(UNITAI_ATTACK_CITY, 0, true, true, bIgnoreFaster))
	{
		return;
	}

	// 7.23 neue Lage pruefen: Rueckeroberung oder bedrohte eigene Stadt vor der Belagerung
	if (AI_reactToThreat())
	{
		PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "bedrohte oder verlorene eigene Stadt");
		return;
	}

	// 7.23 Barbarenzug: verletzter Stapel zieht zum Heilen ab, vor der Belagerung, sonst schiesst er jede Runde weiter
	if (AI_barbCampaignHeal())
	{
		return;
	}

	bool bCity = plot()->isCity();

	if (!bCity)
	{
		// 7.23 Stapel des Barbarenzugs steht vor einer anderen Barbarenstadt: sie liegt im Weg und wird das Ziel,
		// sonst belagert AI_siegeCity sie nebenbei ohne Rundenlimit und Fehlschlaege (Germanen vor Angeln T118 bis T292)
		if (bBarbCampaign && PAEGroupAttackers(getGroup()) >= 3)
		{
			CvPlayerAI& kCampOwner = GET_PLAYER(getOwnerINLINE());
			CvCity* pCampTarget = kCampOwner.AI_getBarbCampaignTarget();
			if (pCampTarget != NULL && kCampOwner.AI_getBarbSiegeTurn() == -1
				&& plotDistance(getX_INLINE(), getY_INLINE(), pCampTarget->getX_INLINE(), pCampTarget->getY_INLINE()) > 1)
			{
				for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
				{
					CvPlot* pAdjPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
					if (pAdjPlot != NULL && pAdjPlot->isCity() && pAdjPlot->getOwnerINLINE() == BARBARIAN_PLAYER
						&& pAdjPlot->getPlotCity() != pCampTarget && pAdjPlot->getNumVisibleEnemyDefenders(this) > 0)
					{
						kCampOwner.AI_switchBarbCampaignTarget(pAdjPlot->getPlotCity(), this, PAEHasPathToCity(this, pCampTarget));
						break;
					}
				}
			}
		}

		// 7.23 vor der Zielstadt des Barbarenzugs entscheidet nur die Belagerung ueber den Sturm, vorher griff der Stapel ab 80 Prozent Staerke trotzdem an
		bool bBarbSiege = false;
		if (!isHuman() && !isBarbarian() && PAEisRoundCombat() && GET_PLAYER(getOwnerINLINE()).AI_barbCampaignAreaBlocked(area()) == NULL)
		{
			CvCity* pSiegeTarget = GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignTarget();
			bBarbSiege = (pSiegeTarget != NULL && GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignStaging() != NULL && pSiegeTarget->area() == area()
				&& plotDistance(getX_INLINE(), getY_INLINE(), pSiegeTarget->getX_INLINE(), pSiegeTarget->getY_INLINE()) <= 1
				&& pSiegeTarget->plot()->getNumVisibleEnemyDefenders(this) > 0);
		}

		// 7.19.2 eigene Belagerung vor der BTS Logik
		if (AI_siegeCity())
		{
			PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "belagert eine andere Stadt");
			return;
		}

		if (AI_bombardCity())
		{
			PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "beschiesst eine andere Stadt");
			return;
		}

		//stack attack
		if (!bBarbSiege && getGroup()->getNumUnits() > 1)
		{
			if (AI_stackAttackCity(1, 250, true))
			{
				return;
			}
		}

		//stack attack
		if (!bBarbSiege && getGroup()->getNumUnits() > 1)
		{
			if (AI_stackAttackCity(1, 110, true))
			{
				return;
			}
		}
	}

	if (AI_groupMergeRange(UNITAI_ATTACK_CITY, 2, true, true, bIgnoreFaster))
	{
		PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "will zu einer Gruppe im Umkreis 2, kommt aber nicht hin");
		return;
	}

	if (!bBarbCampaign && AI_heal(30, 1))
	{
		PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, "heilt verletzte Einheiten");
		return;
	}

	// 7.23 Barbarenfeldzug: in der Sammelstadt sammeln, mit vollem Stapel zur Zielstadt
	// Auch wenn das Gebiet nur wegen Barbaren defensiv ist. Vor der Stadt: 5 Runden belagern,
	// dann ab 40 Prozent Chance angreifen, sonst Nachschub anfordern; nach 15 Runden Ziel 20 Runden sperren
	if (!isBarbarian() && GET_PLAYER(getOwnerINLINE()).AI_barbCampaignAreaBlocked(area()) == NULL)
	{
		CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
		CvCity* pBarbTarget = kOwner.AI_getBarbCampaignTarget();
		CvCity* pStaging = kOwner.AI_getBarbCampaignStaging();
		if (pBarbTarget != NULL && pStaging != NULL && pBarbTarget->area() == area())
		{
			int iNeeded = kOwner.AI_getBarbDepartStack(); // 7.23 sinkt nach langem Sammeln
			int iNumUnits = PAEGroupAttackers(getGroup()); // 7.23 nur Einheiten, die angreifen koennen
			int iTurn = GC.getGameINLINE().getGameTurn();
			// 7.23 Sammeln neben der Sammelstadt, die Stadt kann den Stapel nicht versorgen
			CvPlot* pGather = PAECityGatherPlot(pStaging);
			bool bAtStaging = atPlot(pGather);
			bool bNearTarget = (plotDistance(getX_INLINE(), getY_INLINE(), pBarbTarget->getX_INLINE(), pBarbTarget->getY_INLINE()) <= 1);
			bool bSiege = (kOwner.AI_getBarbSiegeTurn() != -1);
			CvString szTarget = PAEAILogName(pBarbTarget->getName().GetCString());

			// 7.23 kein Landweg: Ziel 10 Runden sperren, schon beim ersten Kaempfer am Sammelpunkt und nicht erst mit vollem Stapel
			// Erst nach 5 Runden ohne Weg, Korinth gab Megalopolis auf und stuermte es 4 Runden spaeter
			if (!bSiege && !bNearTarget && (bAtStaging || iNumUnits >= iNeeded))
			{
				bool bPath = PAEHasPathToCity(this, pBarbTarget);
				int iNoPathTurns = kOwner.AI_noteBarbNoPath(pBarbTarget->getID(), bPath);
				if (!bPath)
				{
					bool bGiveUp = (iNoPathTurns >= 5);
					if (PAE_AI_LOG_ON(1) && (bGiveUp || PAEAILogOncePerTurn(getOwnerINLINE(), pBarbTarget->plot(), 3)))
					{
						// Weg ueber Felder mit Feinden vorhanden: nur versperrt, sonst Wasser, Berge oder Grenzen
						bool bBlocked = generatePath(pBarbTarget->plot(), MOVE_THROUGH_ENEMY, false);
						PAEAILog("%s BARBARENZUG %s %s bei %d,%d%s, Grund: kein Weg von %d,%d seit %d Runden, %s, Gruppe %d von %d", PAEAILogPlayer(getOwnerINLINE()).c_str(),
							bGiveUp ? "gibt auf:" : "wartet auf Weg nach", szTarget.c_str(), pBarbTarget->getX_INLINE(), pBarbTarget->getY_INLINE(), bGiveUp ? ", Ziel 10 Runden gesperrt" : "",
							getX_INLINE(), getY_INLINE(), iNoPathTurns, bBlocked ? "Feind im Weg" : "Wasser, Berge oder Grenze", iNumUnits, iNeeded);
					}
					if (bGiveUp)
					{
						kOwner.AI_blacklistBarbCity(pBarbTarget->getID(), 10);
						getGroup()->pushMission(MISSION_SKIP);
						return;
					}
					// voller Stapel wartet, kleinere Gruppen sammeln unten weiter
					if (iNumUnits >= iNeeded)
					{
						getGroup()->pushMission(MISSION_SKIP);
						return;
					}
				}
			}

			// Belagerung ohne eigene Stadtangreifer neben der Stadt ist zusammengebrochen
			if (bSiege && !bNearTarget)
			{
				int iBesiegers = 0;
				for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
				{
					CvPlot* pAdj = plotDirection(pBarbTarget->getX_INLINE(), pBarbTarget->getY_INLINE(), (DirectionTypes)iDir);
					if (pAdj != NULL)
					{
						iBesiegers += pAdj->plotCount(PUF_isUnitAIType, UNITAI_ATTACK_CITY, -1, getOwnerINLINE());
					}
				}
				// 7.23 auch mit 1 oder 2 Resten nach 3 Runden: Karthago stand T84 bis T116 mit 1 Einheit vor Briganten,
				// der Rest sammelte so lange in Karthago
				if (iBesiegers == 0 || (iBesiegers < 3 && iTurn - kOwner.AI_getBarbSiegeTurn() >= 3))
				{
					if (PAE_AI_LOG_ON(1))
					{
						PAEAILog("%s BARBARENZUG Belagerung von %s zusammengebrochen, %d Stadtangreifer an der Stadt, neu sammeln in %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), szTarget.c_str(), iBesiegers, PAEAILogName(pStaging->getName().GetCString()).c_str());
					}
					kOwner.AI_setBarbSiegeTurn(-1);
					bSiege = false;
				}
			}

			// 7.23 Rundenlimit vor der Stadt bzw. Hauptstapel heilt voll: zurueck in die Sammelstadt
			if (bNearTarget && (kOwner.AI_isBarbFullHeal() || (kOwner.AI_getBarbFrontStart() != -1 && iTurn - kOwner.AI_getBarbFrontStart() >= PAE_BARB_FRONT_LIMIT)))
			{
				if (PAEBarbFrontWithdraw(this, pBarbTarget, pStaging, iTurn - kOwner.AI_getBarbFrontStart()))
				{
					return;
				}
			}

			if (bNearTarget && (iNumUnits >= iNeeded || iNumUnits >= 3))
			{
				if (kOwner.AI_getBarbFrontStart() == -1 && !kOwner.AI_isBarbFullHeal())
				{
					kOwner.AI_setBarbFrontStart(iTurn);
				}
				if (!bSiege)
				{
					kOwner.AI_setBarbSiegeTurn(iTurn);
				}
				int iWait = iTurn - kOwner.AI_getBarbSiegeTurn();
				int iOdds = getGroup()->AI_attackOdds(pBarbTarget->plot(), true);
				// 7.23 PAE-Kampfrunden: Angriff, wenn der Stapel nach Abzug der Heilung vorankommt
				bool bAttackNow = (iOdds >= 40);
				if (PAEisRoundCombat())
				{
					int iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath;
					PAEStackAssault(getGroup(), pBarbTarget->plot(), getOwnerINLINE(), iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath);
					bAttackNow = PAEStackShouldStorm(iExpDamage, iDefHP, iHeal, iMaxDeath, iNumUnits, pBarbTarget->plot()->getNumVisibleEnemyDefenders(this));
					iOdds = (iDefHP > 0) ? std::max(0, (iExpDamage - iHeal) * 100 / iDefHP) : 0; // fuer das Log: Fortschritt je Runde in Prozent
				}
				// 7.23 Einnahme berechnet: sofort, ohne 5 Runden Belagerung
				int iCapUsed = 0, iCapDeath = 0;
				bool bCapture = PAEisRoundCombat() && PAEStackCaptureSim(getGroup(), pBarbTarget->plot(), getOwnerINLINE(), 60, iCapUsed, iCapDeath);

				if ((iWait >= 5 && bAttackNow) || bCapture)
				{
					if (PAE_AI_LOG_ON(1))
					{
						PAEAILog("%s BARBARENZUG Stapel %d Einheiten greift %s an nach %d Runden Belagerung, Chance bzw. Fortschritt %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), iNumUnits, szTarget.c_str(), iWait, iOdds);
					}
					CvPlot* pFromPlot = plot();
					PlayerTypes eOwner = getOwnerINLINE();
					int iOwnBefore = pFromPlot->plotCount(PUF_isPlayer, eOwner);
					int iDefBefore = PAEAttackCountDefenders(pBarbTarget->plot(), eOwner);
					CvPlot* pTargetPlot = pBarbTarget->plot();
					PAEFireRangedNeighbours(pTargetPlot, eOwner, getGroup()); // 7.23 Fernstapel schiesst vor dem Sturm
					if (!pTargetPlot->isCity() || pTargetPlot->getNumVisibleEnemyDefenders(this) == 0)
					{
						return;
					}
					getGroup()->pushMission(MISSION_MOVE_TO, pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), MOVE_DIRECT_ATTACK);
					if (PAE_AI_LOG_ON(1) && !PAEAttackStarted(pFromPlot, pTargetPlot, eOwner, iOwnBefore, iDefBefore))
					{
						PAEAILog("%s ANGRIFF ausgeblieben: Barbarenzug auf %s von %d,%d, %s", PAEAILogPlayer(eOwner).c_str(), szTarget.c_str(), pFromPlot->getX_INLINE(), pFromPlot->getY_INLINE(), PAEAttackBlockInfo(pFromPlot, pTargetPlot, eOwner).c_str());
					}
					return;
				}
				if (iWait >= 15)
				{
					if (PAE_AI_LOG_ON(1))
					{
						PAEAILog("%s BARBARENZUG gibt %s auf nach %d Runden Belagerung, Chance %d, Stapel %d von %d, Ziel 10 Runden gesperrt", PAEAILogPlayer(getOwnerINLINE()).c_str(), szTarget.c_str(), iWait, iOdds, iNumUnits, iNeeded);
					}
					kOwner.AI_blacklistBarbCity(pBarbTarget->getID(), 10); // 7.23 10 statt 20, Barbaren verkaufen sonst ihre Verteidiger
					getGroup()->pushMission(MISSION_SKIP);
					return;
				}
				if (iWait >= 5 && kOwner.AI_getBarbStackExtra() == 0)
				{
					kOwner.AI_raiseBarbStack(2);
					if (PAE_AI_LOG_ON(1))
					{
						PAEAILog("%s BARBARENZUG vor %s: Chance bzw. Fortschritt nur %d, fordert Nachschub, Stapel jetzt %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szTarget.c_str(), iOdds, kOwner.AI_getBarbCampaignStack());
					}
				}
				// 7.23 steht der Stapel jenseits eines Flusses, auf eine Seite ohne Fluss wechseln
				if (AI_siegeAvoidRiver(pBarbTarget))
				{
					return;
				}
				// 7.23 lange Belagerung: Umland pluendern
				if (iWait >= 2)
				{
					AI_siegePillage(getGroup(), pBarbTarget->plot());
				}
				if (PAE_AI_LOG_ON((iWait % 5 == 0) ? 1 : 2) && PAEAILogOncePerTurn(getOwnerINLINE(), pBarbTarget->plot(), 0))
				{
					PAEAILog("%s BARBARENZUG Stapel %d Einheiten wartet vor %s, Runde %d der Belagerung, Chance bzw. Fortschritt %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), iNumUnits, szTarget.c_str(), iWait, iOdds);
				}
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
			else if (bNearTarget && bSiege)
			{
				// kleiner Nachschub neben der Stadt: auf das Zusammenschliessen warten
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
			else if (iNumUnits >= iNeeded)
			{
				if (bAtStaging)
				{
					kOwner.AI_setBarbFullHeal(false); // 7.23 geheilt, neu anruecken
					kOwner.AI_setBarbFrontStart(-1); // 7.23 Rundenlimit zaehlt ab dem Eintreffen neu
				}
				if (bAtStaging && PAE_AI_LOG_ON(1))
				{
					PAEAILog("%s BARBARENZUG Stapel %d Einheiten zieht von %s nach %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), iNumUnits,
						PAEAILogName(pStaging->getName().GetCString()).c_str(), szTarget.c_str());
				}
				// 7.23 KI-Log: Lage der Felder neben der Zielstadt, falls der Stapel gleich nicht vom Fleck kommt
				CvString szMarch;
				if (iStallBefore > 0)
				{
					int iValid = 0, iEnemy = 0, iPath = 0, iBestTurns = MAX_INT, iEndX = -1, iEndY = -1;
					for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
					{
						CvPlot* pAdj = plotDirection(pBarbTarget->getX_INLINE(), pBarbTarget->getY_INLINE(), (DirectionTypes)iDir);
						if (pAdj == NULL || !AI_plotValid(pAdj))
						{
							continue;
						}
						iValid++;
						if (pAdj->isVisibleEnemyUnit(this))
						{
							iEnemy++;
							continue;
						}
						int iAdjTurns;
						if (generatePath(pAdj, 0, true, &iAdjTurns))
						{
							iPath++;
							if (iAdjTurns < iBestTurns)
							{
								iBestTurns = iAdjTurns;
								iEndX = getPathEndTurnPlot()->getX_INLINE();
								iEndY = getPathEndTurnPlot()->getY_INLINE();
							}
						}
					}
					szMarch.Format("Felder neben der Stadt: %d begehbar, %d mit Feind, %d mit Weg, kuerzester %d Runden, Zugende %d,%d, alle beweglich %s",
						iValid, iEnemy, iPath, (iPath > 0) ? iBestTurns : -1, iEndX, iEndY, getGroup()->canAllMove() ? "ja" : "nein");
				}
				if (AI_goToTargetCity(pBarbTarget, 0))
				{
					PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, ("Marschbefehl ohne Bewegung, " + szMarch).c_str());
					return;
				}
				PAELogBarbStall(eStallOwner, pStallPlot, iStallBefore, szStall, ("kein Marschziel, " + szMarch).c_str());
			}
			else if (bSiege && (iNumUnits >= 2 || plotDistance(getX_INLINE(), getY_INLINE(), pBarbTarget->getX_INLINE(), pBarbTarget->getY_INLINE()) <= 3))
			{
				// Nachschub direkt zur Belagerung, 7.23 allein nur aus der Naehe
				if (AI_goToTargetCity(pBarbTarget, 0))
				{
					return;
				}
			}
			else if (!bAtStaging)
			{
				int iPathTurns;
				if (generatePath(pGather, MOVE_SAFE_TERRITORY, true, &iPathTurns))
				{
					getGroup()->pushMission(MISSION_MOVE_TO, pGather->getX_INLINE(), pGather->getY_INLINE(), MOVE_SAFE_TERRITORY);
					return;
				}
				// 7.23 kein Weg durch eigenes Gebiet, weil Barbarenkultur dazwischen liegt: direkt, wenn der Zwischenhalt nicht zu gefaehrlich ist
				if (generatePath(pGather, 0, true, &iPathTurns) && iPathTurns <= 6)
				{
					CvPlot* pEndPlot = getPathEndTurnPlot();
					if (pEndPlot != NULL && (pEndPlot == pGather || pEndPlot->isCity() || kOwner.AI_getEnemyPlotStrength(pEndPlot, 1, false, false) <= getGroup()->AI_sumStrength(NULL, DOMAIN_LAND)))
					{
						if (PAE_AI_LOG_ON(2))
						{
							PAEAILog("%s BARBARENZUG %d Einheiten von %d,%d zum Sammelpunkt %d,%d, %d Runden, Grund: kein Weg durch eigenes Gebiet", PAEAILogPlayer(getOwnerINLINE()).c_str(), getGroup()->getNumUnits(),
								getX_INLINE(), getY_INLINE(), pGather->getX_INLINE(), pGather->getY_INLINE(), iPathTurns);
						}
						getGroup()->pushMission(MISSION_MOVE_TO, pGather->getX_INLINE(), pGather->getY_INLINE(), 0);
						return;
					}
				}
			}
			else
			{
				if (AI_groupMergeRange(UNITAI_ATTACK_CITY, 0, false, true, false))
				{
					return;
				}
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
		}
	}

	// 7.23 Nachschub zu einer laufenden Belagerung einer Stadt eines Volkes (Belagerung halten in AI_siegeCity)
	if (!isBarbarian())
	{
		CvCity* pSiegeCity = GET_PLAYER(getOwnerINLINE()).AI_getWarSiegeCity(area());
		if (pSiegeCity != NULL && plotDistance(getX_INLINE(), getY_INLINE(), pSiegeCity->getX_INLINE(), pSiegeCity->getY_INLINE()) > 1
			&& plotDistance(getX_INLINE(), getY_INLINE(), pSiegeCity->getX_INLINE(), pSiegeCity->getY_INLINE()) <= 12
			&& (PAEGroupAttackers(getGroup()) >= 2 || plotDistance(getX_INLINE(), getY_INLINE(), pSiegeCity->getX_INLINE(), pSiegeCity->getY_INLINE()) <= 3)) // 7.23 allein nur aus der Naehe
		{
			if (AI_goToTargetCity(pSiegeCity, 0))
			{
				if (PAE_AI_LOG_ON(2))
				{
					PAEAILog("%s BELAGERUNG %s: Nachschub %d Einheiten von %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pSiegeCity->getName().GetCString()).c_str(), getGroup()->getNumUnits(), getX_INLINE(), getY_INLINE());
				}
				return;
			}
		}
	}

	bool bHuntBarbs = false;
	if (area()->getCitiesPerPlayer(BARBARIAN_PLAYER) > 0)
	{
		if ((area()->getAreaAIType(getTeam()) != AREAAI_OFFENSIVE) && (area()->getAreaAIType(getTeam()) != AREAAI_DEFENSIVE))
		{
			bHuntBarbs = true;
		}
	}
	// 7.21: Barbarenstaedte haben in PAE mindestens 3 Verteidiger, Stapel braucht deren Zahl plus 2, mindestens 5
	int iBarbStack = 3;
	if (bHuntBarbs)
	{
		iBarbStack = 5;
		int iBestDist = MAX_INT;
		int iLoopBarb;
		for (CvCity* pBarbCity = GET_PLAYER(BARBARIAN_PLAYER).firstCity(&iLoopBarb); pBarbCity != NULL; pBarbCity = GET_PLAYER(BARBARIAN_PLAYER).nextCity(&iLoopBarb))
		{
			if (pBarbCity->area() == area() && pBarbCity->isRevealed(getTeam(), false))
			{
				int iDist = plotDistance(getX_INLINE(), getY_INLINE(), pBarbCity->getX_INLINE(), pBarbCity->getY_INLINE());
				if (iDist < iBestDist)
				{
					iBestDist = iDist;
					iBarbStack = std::max(5, pBarbCity->plot()->getNumDefenders(BARBARIAN_PLAYER) + 2);
				}
			}
		}
	}
	bool bReadyToAttack = ((getGroup()->getNumUnits() >= (bHuntBarbs ? iBarbStack : AI_stackOfDoomExtra())));
	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (!bLandWar)
		{
			if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, NO_UNITAI, -1, -1, -1, -1, MOVE_SAFE_TERRITORY, 4))
			{
				return;
			}
		}

		if (!bReadyToAttack)
		{
			int iTargetCount = GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_GROUP);
			if ((iTargetCount * 5) > getGroup()->getNumUnits())
			{
				if (AI_moveToStagingCity())
				{
					return;
				}
			}
		}
	}

	if (collateralDamage() > 0)
	{
		if (AI_anyAttack(1, 45, 3))
		{
			return;
		}
	}

	if (AI_anyAttack(1, 60))
	{
		return;
	}

	bool bAtWar = isEnemy(plot()->getTeam());

	if (bAtWar && (getGroup()->getNumUnits() <= 2))
	{
		if (AI_pillageRange(3, 11))
		{
			return;
		}

		if (AI_pillageRange(1))
		{
			return;
		}
	}

	if (AI_heal(50, 3))
	{
		return;
	}

	if (!isEnemy(plot()->getTeam()))
	{
		if (AI_heal())
		{
			return;
		}

		if ((getGroup()->getNumUnits() == 1) && (getTeam() != plot()->getTeam()))
		{
			if (AI_retreatToCity())
			{
				return;
			}
		}
	}

	if (!bReadyToAttack && !noDefensiveBonus())
	{
		if (AI_guardCity(false, false))
		{
			return;
		}
	}

	//XXX more sophisticated logic for attacking is long overdue here
//	if ((area()->getAreaAIType(getTeam()) == AREAAI_OFFENSIVE) ||
//		  (atWar(getTeam(), plot()->getTeam())) ||
//			((area()->getAreaAIType(getTeam()) == AREAAI_DEFENSIVE) && (getGroup()->getNumUnits() >= AI_stackOfDoomExtra())))
	if (bReadyToAttack)
	{
		if (bHuntBarbs && AI_targetBarbCity())
		{
			return;
		}
		else if (bLandWar)
		{
			if (AI_targetCity())
			{
				return;
			}
			CvTeamAI& kTeam = GET_TEAM(getTeam());
			if (kTeam.getAnyWarPlanCount(true) > 0)
			{
				CvCity* pTargetCity = area()->getTargetCity(getOwnerINLINE());

				if (pTargetCity != NULL)
				{
					if (AI_solveBlockageProblem(pTargetCity->plot(), (kTeam.getAtWarCount(true) == 0)))
					{
						return;
					}
				}
			}
		}
	}
	else
	{
		if ((bombardRate() > 0) && noDefensiveBonus())
		{
			if (AI_group(UNITAI_ATTACK_CITY, -1, -1, -1, bIgnoreFaster, true, true, /*iMaxPath*/ 10, /*bAllowRegrouping*/ true))
			{
				return;
			}
		}
		else
		{
			if (AI_group(UNITAI_ATTACK_CITY, AI_stackOfDoomExtra() * 2, -1, -1, bIgnoreFaster, true, true, /*iMaxPath*/ 10, /*bAllowRegrouping*/ false))
			{
				return;
			}
		}
	}

	if (AI_moveToStagingCity())
	{
		return;
	}

	if (AI_offensiveAirlift())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_attackCityLemmingMove()
{
	if (AI_cityAttack(1, 80)) 
	{ 
		return; 
	} 

	if (AI_bombardCity())
	{ 
		return; 
	} 

	if (AI_cityAttack(1, 40)) 
	{ 
		return; 
	} 

	if (AI_targetCity(MOVE_THROUGH_ENEMY)) 
	{ 
		return; 
	} 

	if (AI_anyAttack(1, 70)) 
	{ 
		return; 
	} 

	if (AI_anyAttack(1, 0)) 
	{ 
		return; 
	} 

	getGroup()->pushMission(MISSION_SKIP);
}


void CvUnitAI::AI_collateralMove()
{
	PROFILE_FUNC();
	
	if (AI_leaveAttack(1, 20, 100))
	{
		return;
	}

	if (AI_guardCity(false, true, 1))
	{
		return;
	}

	if (AI_heal(30, 1))
	{
		return;
	}

	if (AI_cityAttack(1, 35))
	{
		return;
	}

	if (AI_anyAttack(1, 45, 3))
	{
		return;
	}

	if (AI_anyAttack(1, 55, 2))
	{
		return;
	}

	if (AI_anyAttack(1, 35, 3))
	{
		return;
	}

	if (AI_anyAttack(1, 30, 4))
	{
		return;
	}

	if (AI_anyAttack(1, 20, 5))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (!noDefensiveBonus())
	{
		if (AI_guardCity(false, false))
		{
			return;
		}
	}

	if (AI_anyAttack(2, 55, 3))
	{
		return;
	}

	if (AI_cityAttack(2, 50))
	{
		return;
	}

	if (AI_anyAttack(2, 60))
	{
		return;
	}

	if (AI_protect(50))
	{
		return;
	}

	if (AI_guardCity(false, true, 3))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_pillageMove()
{
	PROFILE_FUNC();

	if (AI_guardCity(false, true, 1))
	{
		return;
	}

	if (AI_heal(30, 1))
	{
		return;
	}

	//join any city attacks in progress
	if (plot()->getOwnerINLINE() != getOwnerINLINE())
	{
		if (AI_groupMergeRange(UNITAI_ATTACK_CITY, 1, true, true))
		{
			return;
		}
	}
	
	if (AI_cityAttack(1, 55))
	{
		return;
	}

	if (AI_anyAttack(1, 65))
	{
		return;
	}

	if (!noDefensiveBonus())
	{
		if (AI_guardCity(false, false))
		{
			return;
		}
	}
	
	if (AI_pillageRange(3, 11))
	{
		return;
	}
	
	if (AI_choke(1))
	{
		return;
	}

	if (AI_pillageRange(1))
	{
		return;
	}

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, UNITAI_ATTACK, -1, -1, -1, -1, MOVE_SAFE_TERRITORY, 4))
		{
			return;
		}
	}

	if (AI_heal(50, 3))
	{
		return;
	}

	if (!isEnemy(plot()->getTeam()))
	{
		if (AI_heal())
		{
			return;
		}
	}

	if (AI_group(UNITAI_PILLAGE, /*iMaxGroup*/ 1, /*iMaxOwnUnitAI*/ 1, -1, /*bIgnoreFaster*/ true, false, false, /*iMaxPath*/ 3))
	{
		return;
	}

	if ((area()->getAreaAIType(getTeam()) == AREAAI_OFFENSIVE) || isEnemy(plot()->getTeam()))
	{
		if (AI_pillage(20))
		{
			return;
		}
	}

	if (AI_heal())
	{
		return;
	}

	if (AI_guardCity(false, true, 3))
	{
		return;
	}

	if (AI_offensiveAirlift())
	{
		return;
	}

	if (AI_travelToUpgradeCity())
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_reserveMove()
{
	PROFILE_FUNC();
	
	bool bDanger = (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 3));


	if (bDanger && AI_leaveAttack(2, 55, 130))
	{
		return;
	}
	
	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, -1, -1, 1, -1, MOVE_SAFE_TERRITORY))
		{
			return;
		}
		if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_WORKER, -1, -1, 1, -1, MOVE_SAFE_TERRITORY))
		{
			return;
		}
	}
	
	if (!bDanger)
	{
		if (AI_group(UNITAI_SETTLE, 2, -1, -1, false, false, false, 3, true))
		{
			return;
		}
	}
	
	if (canDefend())
	{
		if (AI_guardCity(true))
		{
			return;
		}
	
		if (!noDefensiveBonus())
		{
			if (AI_guardFort(false))
			{
				return;
			}
		}
		
		if (AI_guardCityAirlift())
		{
			return;
		}

		if (AI_guardCity(false, true, 1))
		{
			return;
		}
	
		if (AI_guardCitySite())
		{
			return;
		}
	
		if (!noDefensiveBonus())
		{
			if (AI_guardFort(true))
			{
				return;
			}
		
			if (AI_guardBonus(15))
			{
				return;
			}
		}

		if (AI_heal(30, 1))
		{
			return;
		}

		if (bDanger)
		{
			if (AI_cityAttack(1, 55))
			{
				return;
			}

			if (AI_anyAttack(1, 60))
			{
				return;
			}
		}

		if (!noDefensiveBonus())
		{
			if (AI_guardCity(false, false))
			{
				return;
			}
		}
	
		if (bDanger)
		{
			if (AI_cityAttack(3, 45))
			{
				return;
			}

			if (AI_anyAttack(3, 50))
			{
				return;
			}
		}

		if (AI_protect(45))
		{
			return;
		}

		if (AI_guardCity(false, true, 3))
		{
			return;
		}

		if (AI_defend())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_counterMove()
{
	PROFILE_FUNC();

	if (AI_guardCity(false, true, 1))
	{
		return;
	}
	
	if (getSameTileHeal() > 0)
	{
		if (!canAttack())
		{
			if (AI_shadow(UNITAI_ATTACK_CITY))
			{
				return;
			}
		}
	}
	
    AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
    if (plot()->isCity())
    {
        if (plot()->getOwnerINLINE() == getOwnerINLINE())
        {
            if ((eAreaAIType == AREAAI_ASSAULT) || (eAreaAIType == AREAAI_ASSAULT_ASSIST))
            {
                if (AI_offensiveAirlift())
                {
                    return;
                }
            }
        }
    }
    
	bool bDanger = (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 3));

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, UNITAI_ATTACK_CITY, -1, -1, -1, -1, MOVE_SAFE_TERRITORY, 4))
		{
			return;
		}

		if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, UNITAI_ATTACK, -1, -1, -1, -1, MOVE_SAFE_TERRITORY, 4))
		{
			return;
		}
	}

	if (!noDefensiveBonus())
	{
		if (AI_guardCity(false, false))
		{
			return;
		}
	}

	if (bDanger)
	{
		if (AI_cityAttack(1, 30))
		{
			return;
		}

		if (AI_anyAttack(1, 40))
		{
			return;
		}
	}

			if (AI_group(UNITAI_ATTACK_CITY, /*iMaxGroup*/ -1, 2, -1, false, /*bIgnoreOwnUnitType*/ true, /*bStackOfDoom*/ true, /*iMaxPath*/ 6))
			{
				return;
			}
	
	bool bFastMovers = (GET_PLAYER(getOwnerINLINE()).AI_isDoStrategy(AI_STRATEGY_FASTMOVERS));

	if (AI_group(UNITAI_ATTACK, /*iMaxGroup*/ 2, -1, -1, bFastMovers, /*bIgnoreOwnUnitType*/ true, /*bStackOfDoom*/ true, /*iMaxPath*/ 5))
	{
		return;
	}
	
	if (AI_group(UNITAI_ATTACK_CITY, /*iMaxGroup*/ -1, 2, -1, false, /*bIgnoreOwnUnitType*/ true, /*bStackOfDoom*/ true, /*iMaxPath*/ 6))
	{
		return;
	}
	
	if (AI_guardCity(false, true, 3))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (AI_offensiveAirlift())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_cityDefenseMove()
{
	PROFILE_FUNC();
	
	bool bDanger = (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 3));
	
	if (bDanger)
	{
		if (AI_leaveAttack(1, 70, 175))
		{
			return;
		}

		if (AI_chokeDefend())
		{
			return;
		}
	}

	if (AI_guardCityBestDefender())
	{
		return;
	}
	
	if (!bDanger)
	{
		if (plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, -1, -1, 1, -1, MOVE_SAFE_TERRITORY, 1))
			{
				return;
			}
		}
	}
	
	if (AI_guardCityMinDefender(true))
	{
		return;
	}

	if (AI_guardCity(true))
	{
		return;
	}
	
	if (!bDanger)
	{
		if (AI_group(UNITAI_SETTLE, /*iMaxGroup*/ 1, -1, -1, false, false, false, /*iMaxPath*/ 2, /*bAllowRegrouping*/ true))
		{
			return;
		}

		if (AI_group(UNITAI_SETTLE, /*iMaxGroup*/ 2, -1, -1, false, false, false, /*iMaxPath*/ 2, /*bAllowRegrouping*/ true))
		{
			return;
		}

		if (plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, -1, -1, 1, -1, MOVE_SAFE_TERRITORY))
			{
				return;
			}
		}
	}
	
	AreaAITypes eAreaAI = area()->getAreaAIType(getTeam());
	if ((eAreaAI == AREAAI_ASSAULT) || (eAreaAI == AREAAI_ASSAULT_MASSING) || (eAreaAI == AREAAI_ASSAULT_ASSIST))
	{
		if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, UNITAI_ATTACK_CITY, -1, -1, -1, 0, MOVE_SAFE_TERRITORY))
		{
			return;
		}		
	}
	
	if ((AI_getBirthmark() % 4) == 0)
	{
		if (AI_guardFort())
		{
			return;
		}
	}

	if (AI_guardCityAirlift())
	{
		return;
	}

	if (AI_guardCity(false, true, 1))
	{
		return;
	}

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, 3, -1, -1, -1, MOVE_SAFE_TERRITORY))
		{
			// will enter here if in danger
			return;
		}
	}

	if (AI_guardCity(false, true))
	{
		return;
	}
	if (!isBarbarian() && ((area()->getAreaAIType(getTeam()) == AREAAI_OFFENSIVE) || (area()->getAreaAIType(getTeam()) == AREAAI_MASSING)))
	{
			if (AI_group(UNITAI_ATTACK_CITY, -1, 2, 4, /*bIgnoreFaster*/ true))
			{
				return;
			}
		}
	
	if (area()->getAreaAIType(getTeam()) == AREAAI_ASSAULT)
	{
		if (AI_load(UNITAI_ASSAULT_SEA, MISSIONAI_LOAD_ASSAULT, UNITAI_ATTACK_CITY, 1, 2, -1, 1, MOVE_SAFE_TERRITORY))
		{
			// does this ever occur? the previous settler check is less strict, this one should never be true (I think)
			FAssertMsg(false, "unexpected settler load (non-fatal)");
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_cityDefenseExtraMove()
{
	PROFILE_FUNC();

	CvCity* pCity;

	if (AI_leaveAttack(2, 55, 150))
	{
		return;
	}
	
	if (AI_chokeDefend())
	{
		return;
	}

	if (AI_guardCityBestDefender())
	{
		return;
	}

	if (AI_guardCity(true))
	{
		return;
	}

	if (AI_group(UNITAI_SETTLE, /*iMaxGroup*/ 1, -1, -1, false, false, false, /*iMaxPath*/ 2, /*bAllowRegrouping*/ true))
	{
		return;
	}

	if (AI_group(UNITAI_SETTLE, /*iMaxGroup*/ 2, -1, -1, false, false, false, /*iMaxPath*/ 2, /*bAllowRegrouping*/ true))
	{
		return;
	}

	pCity = plot()->getPlotCity();

	if ((pCity != NULL) && (pCity->getOwnerINLINE() == getOwnerINLINE())) // XXX check for other team?
	{
		if (plot()->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE(), NO_TEAM, PUF_isUnitAIType, AI_getUnitAIType()) == 1)
		{
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
	}

	if (AI_guardCityAirlift())
	{
		return;
	}

	if (AI_guardCity(false, true, 1))
	{
		return;
	}

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		if (AI_load(UNITAI_SETTLER_SEA, MISSIONAI_LOAD_SETTLER, UNITAI_SETTLE, 3, -1, -1, -1, MOVE_SAFE_TERRITORY, 3))
		{
			return;
		}
	}

	if (AI_guardCity(false, true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_exploreMove()
{
	PROFILE_FUNC();

	if (!isHuman() && canAttack())
	{
		if (AI_cityAttack(1, 60))
		{
			return;
		}

		if (AI_anyAttack(1, 70))
		{
			return;
		}
	}

	if (getDamage() > 0)
	{
		if ((plot()->getFeatureType() == NO_FEATURE) || (GC.getFeatureInfo(plot()->getFeatureType()).getTurnDamage() == 0))
		{
			getGroup()->pushMission(MISSION_HEAL);
			return;
		}
	}

	if (!isHuman())
	{
		if (AI_pillageRange(1))
		{
			return;
		}

		if (AI_cityAttack(3, 80))
		{
			return;
		}
	}

	if (AI_goody(4))
	{
		return;
	}

	if (AI_exploreRange(3))
	{
		return;
	}

	if (!isHuman())
	{
		if (AI_pillageRange(3))
		{
			return;
		}
	}

	if (AI_explore())
	{
		return;
	}

	if (!isHuman())
	{
		if (AI_pillage())
		{
			return;
		}
	}

	if (!isHuman())
	{
		if (AI_travelToUpgradeCity())
		{
			return;
		}
	}

	if (!isHuman() && (AI_getUnitAIType() == UNITAI_EXPLORE))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(area(), UNITAI_EXPLORE) > GET_PLAYER(getOwnerINLINE()).AI_neededExplorers(area()))
		{
			if (GET_PLAYER(getOwnerINLINE()).calculateUnitCost() > 0)
			{
				scrap();
				return;
			}
		}
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_missionaryMove()
{
	PROFILE_FUNC();

	if (AI_spreadReligion())
	{
		return;
	}

	if (AI_spreadCorporation())
	{
		return;
	}
	
	if (!isHuman() || (isAutomated() && GET_TEAM(getTeam()).getAtWarCount(true) == 0))
	{
		if (!isHuman() || (getGameTurnCreated() < GC.getGame().getGameTurn()))
		{
			if (AI_spreadReligionAirlift())
			{
				return;
			}
			if (AI_spreadCorporationAirlift())
			{
				return;
			}
		}
		
		if (!isHuman())
		{
			if (AI_load(UNITAI_MISSIONARY_SEA, MISSIONAI_LOAD_SPECIAL, NO_UNITAI, -1, -1, -1, 0, MOVE_SAFE_TERRITORY))
			{
				return;
			}

			if (AI_load(UNITAI_MISSIONARY_SEA, MISSIONAI_LOAD_SPECIAL, NO_UNITAI, -1, -1, -1, 0, MOVE_NO_ENEMY_TERRITORY))
			{
				return;
			}
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_prophetMove()
{
	PROFILE_FUNC();

	if (AI_construct(1))
	{
		return;
	}

	if (AI_discover(true, true))
	{
		return;
	}

	if (AI_construct(3))
	{
		return;
	}
	
	int iGoldenAgeValue = (GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / (GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()));
	int iDiscoverValue = std::max(1, getDiscoverResearch(NO_TECH));

	if (((iGoldenAgeValue * 100) / iDiscoverValue) > 60)
	{
        if (AI_goldenAge())
        {
            return;
        }

        if (iDiscoverValue > iGoldenAgeValue)
        {
            if (AI_discover())
            {
                return;
            }
            if (GET_PLAYER(getOwnerINLINE()).getUnitClassCount(getUnitClassType()) > 1)
            {
                if (AI_join())
                {
                    return;
                }
            }
        }
	}
	else
	{
		if (AI_discover())
		{
			return;
		}

		if (AI_join())
		{
			return;
		}
	}

	if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) ||
		  (getGameTurnCreated() < (GC.getGameINLINE().getGameTurn() - 25)))
	{
		if (AI_discover())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_artistMove()
{
	PROFILE_FUNC();
	
	if (AI_artistCultureVictoryMove())
	{
	    return;
	}

	if (AI_construct())
	{
		return;
	}

	if (AI_discover(true, true))
	{
		return;
	}

	if (AI_greatWork())
	{
		return;
	}

	int iGoldenAgeValue = (GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / (GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()));
	int iDiscoverValue = std::max(1, getDiscoverResearch(NO_TECH));

	if (((iGoldenAgeValue * 100) / iDiscoverValue) > 60)
	{
        if (AI_goldenAge())
        {
            return;
        }

        if (iDiscoverValue > iGoldenAgeValue)
        {
            if (AI_discover())
            {
                return;
            }
            if (GET_PLAYER(getOwnerINLINE()).getUnitClassCount(getUnitClassType()) > 1)
            {
                if (AI_join())
                {
                    return;
                }
            }
        }
	}
	else
	{
		if (AI_discover())
		{
			return;
		}

		if (AI_join())
		{
			return;
		}
	}

	if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) ||
		  (getGameTurnCreated() < (GC.getGameINLINE().getGameTurn() - 25)))
	{
		if (AI_discover())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_scientistMove()
{
	PROFILE_FUNC();

	if (AI_discover(true, true))
	{
		return;
	}

	if (AI_construct(MAX_INT, 1))
	{
		return;
	}
	if (GET_PLAYER(getOwnerINLINE()).getCurrentEra() < 3)
	{
		if (AI_join(2))
		{
			return;
		}		
	}
	
	if (GET_PLAYER(getOwnerINLINE()).getCurrentEra() <= (GC.getNumEraInfos() / 2))
	{
		if (AI_construct())
		{
			return;
		}
	}

	int iGoldenAgeValue = (GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / (GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()));
	int iDiscoverValue = std::max(1, getDiscoverResearch(NO_TECH));

	if (((iGoldenAgeValue * 100) / iDiscoverValue) > 60)
	{
        if (AI_goldenAge())
        {
            return;
        }

        if (iDiscoverValue > iGoldenAgeValue)
        {
            if (AI_discover())
            {
                return;
            }
            if (GET_PLAYER(getOwnerINLINE()).getUnitClassCount(getUnitClassType()) > 1)
            {
                if (AI_join())
                {
                    return;
                }
            }
        }
	}
	else
	{
		if (AI_discover())
		{
			return;
		}

		if (AI_join())
		{
			return;
		}
	}

	if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) ||
		  (getGameTurnCreated() < (GC.getGameINLINE().getGameTurn() - 25)))
	{
		if (AI_discover())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_generalMove()
{
	PROFILE_FUNC();

	std::vector<UnitAITypes> aeUnitAITypes;
	int iDanger = GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(plot(), 2);
	
	bool bOffenseWar = (area()->getAreaAIType(getTeam()) == AREAAI_OFFENSIVE);
	
	
	if (iDanger > 0)
	{
		aeUnitAITypes.clear();
		aeUnitAITypes.push_back(UNITAI_ATTACK);
		aeUnitAITypes.push_back(UNITAI_COUNTER);
		if (AI_lead(aeUnitAITypes))
		{
			return;
		}
	}
	
	if (AI_construct(1))
	{
		return;
	}
	if (AI_join(1))
	{
		return;
	}
	
	if (bOffenseWar && (GC.getGameINLINE().getSorenRandNum(2, "AI General Lead") == 0))
	{
		aeUnitAITypes.clear();
		aeUnitAITypes.push_back(UNITAI_ATTACK_CITY);
		if (AI_lead(aeUnitAITypes))
		{
			return;
		}
	}
	
	
	if (AI_join(2))
	{
		return;
	}
	
	if (AI_construct(2))
	{
		return;
	}
	if (AI_join(4))
	{
		return;
	}
	
	if (GC.getGameINLINE().getSorenRandNum(3, "AI General Construct") == 0)
	{
		if (AI_construct())
		{
			return;
		}
	}

	if (AI_join())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_merchantMove()
{
	PROFILE_FUNC();

	if (AI_construct())
	{
		return;
	}

	if (AI_discover(true, true))
	{
		return;
	}

	int iGoldenAgeValue = (GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / (GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()));
	int iDiscoverValue = std::max(1, getDiscoverResearch(NO_TECH));

	if (AI_trade(iGoldenAgeValue * 2))
	{
	    return;
	}

	if (((iGoldenAgeValue * 100) / iDiscoverValue) > 60)
	{
        if (AI_goldenAge())
        {
            return;
        }

        if (AI_trade(iGoldenAgeValue))
        {
            return;
        }

        if (iDiscoverValue > iGoldenAgeValue)
        {
            if (AI_discover())
            {
                return;
            }
            if (GET_PLAYER(getOwnerINLINE()).getUnitClassCount(getUnitClassType()) > 1)
            {
                if (AI_join())
                {
                    return;
                }
            }
        }
	}
	else
	{
		if (AI_discover())
		{
			return;
		}

		if (AI_join())
		{
			return;
		}
	}

	if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) ||
		  (getGameTurnCreated() < (GC.getGameINLINE().getGameTurn() - 25)))
	{
		if (AI_discover())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_engineerMove()
{
	PROFILE_FUNC();

	if (AI_construct())
	{
		return;
	}

	if (AI_switchHurry())
	{
		return;
	}

	if (AI_hurry())
	{
		return;
	}

	if (AI_discover(true, true))
	{
		return;
	}

	int iGoldenAgeValue = (GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / (GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()));
	int iDiscoverValue = std::max(1, getDiscoverResearch(NO_TECH));

	if (((iGoldenAgeValue * 100) / iDiscoverValue) > 60)
	{
        if (AI_goldenAge())
        {
            return;
        }

        if (iDiscoverValue > iGoldenAgeValue)
        {
            if (AI_discover())
            {
                return;
            }
            if (GET_PLAYER(getOwnerINLINE()).getUnitClassCount(getUnitClassType()) > 1)
            {
                if (AI_join())
                {
                    return;
                }
            }
        }
	}
	else
	{
		if (AI_discover())
		{
			return;
		}

		if (AI_join())
		{
			return;
		}
	}

	if ((GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) ||
		  (getGameTurnCreated() < (GC.getGameINLINE().getGameTurn() - 25)))
	{
		if (AI_discover())
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_spyMove()
{
	CvTeamAI& kTeam = GET_TEAM(getTeam());
	int iEspionageChance = 0;
	if (plot()->isOwned() && (plot()->getTeam() != getTeam()))
	{
		switch (kTeam.AI_getAttitude(plot()->getTeam()))
		{
		case ATTITUDE_FURIOUS:
			iEspionageChance = 100;
			break;

		case ATTITUDE_ANNOYED:
			iEspionageChance = 50;
			break;

		case ATTITUDE_CAUTIOUS:
			iEspionageChance = 0;
			break;

		case ATTITUDE_PLEASED:
			iEspionageChance = 0;
			break;

		case ATTITUDE_FRIENDLY:
			iEspionageChance = 0;
			break;

		default:
			FAssert(false);
			break;
		}
		
		WarPlanTypes eWarPlan = kTeam.AI_getWarPlan(plot()->getTeam());
		if (eWarPlan != NO_WARPLAN)
		{
			if (eWarPlan == WARPLAN_LIMITED)
			{
				iEspionageChance += 50;
			}
			else
			{
				iEspionageChance += 10;
			}
		}
		
		if (plot()->isCity() && plot()->getTeam() != getTeam())
		{
			if (getFortifyTurns() >= GC.getDefineINT("MAX_FORTIFY_TURNS"))
			{
				if (AI_espionageSpy())
				{
					return;
				}
			}
			if (GC.getGame().getSorenRandNum(100, "AI Spy Skip Turn") > 5)
			{
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
		}
		
		if (GC.getGameINLINE().getSorenRandNum(100, "AI Spy Espionage") < iEspionageChance)
		{
			if (AI_espionageSpy())
			{
				return;
			}
		}
	}
	
	if (plot()->getTeam() == getTeam())
	{
		if (kTeam.getAnyWarPlanCount(true) == 0)
		{
			if (AI_guardSpy(0))
			{
				return;			
			}
		}
		
		if (GC.getGame().getSorenRandNum(100, "AI Spy pillage improvement") < 25)
		{
			if (AI_bonusOffenseSpy(3))
			{
				return;
			}
		}
		else
		{
			if (AI_cityOffenseSpy(10))
			{
				return;
			}
		}
	}
	
	if (iEspionageChance > 0 && (plot()->isCity() || (plot()->getNonObsoleteBonusType(getTeam()) != NO_BONUS)))
	{
		if (GC.getGame().getSorenRandNum(7, "AI Spy Skip Turn") > 0)
		{
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
	}
	

	if (GC.getGame().getSorenRandNum(4, "AI Spy Choose Movement"))
	{
		if (AI_reconSpy(3))
		{
			return;
		}
	}
	else
	{
		if (AI_cityOffenseSpy(10))
		{
			return;
		}
	}
	
//	int iInfiltrateChance = 25;
//	if (plot()->getPlotCity() != NULL)
//	{
//		if (plot()->getTeam() != getTeam())
//		{
//			iInfiltrateChance += 50;
//		}
//	}

//	if (GC.getGameINLINE().getSorenRandNum(100, "AI Spy Infiltrate") < iInfiltrateChance)
//	{
//		if (AI_infiltrate())
//		{
//			return;
//		}
//	}
	


	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_ICBMMove()
{
//	CvCity* pCity = plot()->getPlotCity();

//	if (pCity != NULL)
//	{
//		if (pCity->AI_isDanger())
//		{
//			if (!(pCity->AI_isDefended()))
//			{
//				if (AI_airCarrier())
//				{
//					return;
//				}
//			}
//		}
//	}
	
	if (airRange() > 0)
	{
		if (AI_nukeRange(airRange()))
		{
			return;
		}
	}
	else if (AI_nuke())
	{
		return;
	}

	if (isCargo())
	{
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}
	
	if (airRange() > 0)
	{
		if (AI_missileLoad(UNITAI_MISSILE_CARRIER_SEA, 2, true))
		{
			return;
		}
		
		if (AI_missileLoad(UNITAI_MISSILE_CARRIER_SEA, 1, false))
		{
			return;
		}
		
		if (AI_getBirthmark() % 3 == 0)
		{
			if (AI_missileLoad(UNITAI_ATTACK_SEA, 0, false))
			{
				return;
			}
		}
		
		if (AI_airOffensiveCity())
		{
			return;
		}
	}

	getGroup()->pushMission(MISSION_SKIP);
}


void CvUnitAI::AI_workerSeaMove()
{
	PROFILE_FUNC();

	CvCity* pCity;
	
	int iI;

	if (!(getGroup()->canDefend()))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot()))
		{
			if (AI_retreatToCity())
			{
				return;
			}
		}
	}

	if (AI_improveBonus(20))
	{
		return;
	}

	if (AI_improveBonus(10))
	{
		return;
	}

	if (AI_improveBonus())
	{
		return;
	}
	
	if (isHuman())
	{
		FAssert(isAutomated());
		if (plot()->getBonusType() != NO_BONUS)
		{
			if ((plot()->getOwnerINLINE() == getOwnerINLINE()) || (!plot()->isOwned()))
			{
				getGroup()->pushMission(MISSION_SKIP);
				return;
			}
		}
		
		for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
		{
			CvPlot* pLoopPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iI);
			if (pLoopPlot != NULL)
			{
				if (pLoopPlot->getBonusType() != NO_BONUS)
				{
					if (pLoopPlot->isValidDomainForLocation(*this))
					{
						getGroup()->pushMission(MISSION_SKIP);
						return;						
					}					
				}
			}
		}
	}
	
	if (!(isHuman()) && (AI_getUnitAIType() == UNITAI_WORKER_SEA))
	{
		pCity = plot()->getPlotCity();

		if (pCity != NULL)
		{
			if (pCity->getOwnerINLINE() == getOwnerINLINE())
			{
				if (pCity->AI_neededSeaWorkers() == 0)
				{
					if (GC.getGameINLINE().getElapsedGameTurns() > 10)
					{
						if (GET_PLAYER(getOwnerINLINE()).calculateUnitCost() > 0)
						{
							scrap();
							return;
						}
					}
				}
				else
				{
					//Probably icelocked since it can't perform actions.
					scrap();
					return;
				}	
			}
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_barbAttackSeaMove()
{
	PROFILE_FUNC();

	if (GC.getGameINLINE().getSorenRandNum(2, "AI Barb") == 0)
	{
		if (AI_pillageRange(1))
		{
			return;
		}
	}

	if (AI_anyAttack(2, 25))
	{
		return;
	}

	if (AI_pillageRange(4))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_pirateSeaMove()
{
	PROFILE_FUNC();

	CvArea* pWaterArea;

	if (plot()->isCity())
	{
		if (AI_heal())
		{
			return;
		}
	}
	if (plot()->isOwned() && (plot()->getTeam() == getTeam()))
	{
		if (AI_anyAttack(2, 30))
		{
			return;
		}
		
		if (AI_protect(30))
		{
			return;
		}
		
		if (((AI_getBirthmark() / 8) % 2) == 0)
		{
			if (AI_group(UNITAI_PIRATE_SEA, 1, 0))
			{
				return;
			}
		}
	}
	else
	{
		if (AI_anyAttack(2, 51))
		{
			return;
		}
	}

	
	if (GC.getGame().getSorenRandNum(10, "AI Pirate Explore") == 0)
	{
		pWaterArea = plot()->waterArea();

		if (pWaterArea != NULL)
		{
			if (pWaterArea->getNumUnrevealedTiles(getTeam()) > 0)
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_areaMissionAIs(pWaterArea, MISSIONAI_EXPLORE, getGroup()) < (GET_PLAYER(getOwnerINLINE()).AI_neededExplorers(pWaterArea)))
				{
					if (AI_exploreRange(2))
					{
						return;
					}
				}
			}
		}
	}

	if (GC.getGame().getSorenRandNum(11, "AI Pirate Pillage") == 0)
	{
		if (AI_pillageRange(1))
		{
			return;
		}
	}
	
	//Includes heal and retreat to sea routines.
	if (AI_pirateBlockade())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_attackSeaMove()
{
	PROFILE_FUNC();

	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	if (AI_heal(30, 1))
	{
		return;
	}
	
	if (AI_anyAttack(1, 35))
	{
		return;
	}
	
	if (AI_anyAttack(2, 40))
	{
		return;
	}
	
	if (AI_seaBombardRange(6))
	{
		return;
	}
	
	if (AI_heal(50, 3))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}
	
	if (AI_group(UNITAI_CARRIER_SEA, /*iMaxGroup*/ 4, 1, -1, true, false, false, /*iMaxPath*/ 5))
	{
		return;
	}
	
	if (AI_group(UNITAI_ATTACK_SEA, /*iMaxGroup*/ 1, -1, -1, true, false, false, /*iMaxPath*/ 3))
	{
		return;
	}
	
	if (!plot()->isOwned() || !isEnemy(plot()->getTeam()))
	{
		if (AI_shadow(UNITAI_ASSAULT_SEA, 4, 34))
		{
			return;
		}
		
		if (AI_shadow(UNITAI_CARRIER_SEA, 4, 51))
		{
			return;
		}
		if (AI_group(UNITAI_ASSAULT_SEA, -1, 4, -1, false, false, false))
		{
			return;
		}
	}
	
	if (AI_group(UNITAI_CARRIER_SEA, -1, 1, -1, false, false, false))
	{
		return;
	}
	
	if (plot()->isOwned() && (isEnemy(plot()->getTeam())))
	{
		if (AI_blockade())
		{
			return;
		}
	}

	if (AI_pillageRange(4))
	{
		return;
	}
	
	if (AI_protect(35))
	{
		return;
	}

	if (AI_travelToUpgradeCity())
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_reserveSeaMove()
{
	PROFILE_FUNC();

	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	if (AI_guardBonus(30))
	{
		return;
	}

	if (AI_heal(30, 1))
	{
		return;
	}

	if (AI_anyAttack(1, 55))
	{
		return;
	}
	
	if (AI_seaBombardRange(6))
	{
		return;
	}
	
	if (AI_protect(40))
	{
		return;
	}
	
	if (AI_shadow(UNITAI_SETTLER_SEA, 1, -1, true))
	{
		return;
	}
	
	if (AI_group(UNITAI_RESERVE_SEA, 1))
	{
		return;
	}
	
	if (bombardRate() > 0)
	{
		if (AI_shadow(UNITAI_ASSAULT_SEA, 2, 30, true))
		{
			return;
		}
	}

	if (AI_heal(50, 3))
	{
		return;
	}

	if (AI_anyAttack(3, 45))
	{
		return;
	}

	if (AI_heal())
	{
		return;
	}

	if (!isNeverInvisible())
	{
		if (AI_anyAttack(5, 35))
		{
			return;
		}
	}

	if (AI_travelToUpgradeCity())
	{
		return;
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_escortSeaMove()
{
	PROFILE_FUNC();

//	// if we have cargo, possibly convert to UNITAI_ASSAULT_SEA (this will most often happen with galleons)
//	// note, this should not happen when we are not the group head, so escort galleons are fine joining a group, just not as head
//	if (hasCargo() && (getUnitAICargo(UNITAI_ATTACK_CITY) > 0 || getUnitAICargo(UNITAI_ATTACK) > 0))
//	{
//		// non-zero AI_unitValue means that UNITAI_ASSAULT_SEA is valid for this unit (that is the check used everywhere)
//		if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_ASSAULT_SEA, NULL) > 0)
//		{
//			// save old group, so we can merge it back in
//			CvSelectionGroup* pOldGroup = getGroup();
//
//			// this will remove this unit from the current group
//			AI_setUnitAIType(UNITAI_ASSAULT_SEA);
//
//			// merge back the rest of the group into the new group
//			CvSelectionGroup* pNewGroup = getGroup();
//			if (pOldGroup != pNewGroup)
//			{
//				pOldGroup->mergeIntoGroup(pNewGroup);
//			}
//
//			// perform assault sea action
//			AI_assaultSeaMove();
//			return;
//		}
//	}

	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	if (AI_heal(30, 1))
	{
		return;
	}

	if (AI_anyAttack(1, 55))
	{
		return;
	}
	
	if (AI_group(UNITAI_CARRIER_SEA, -1, /*iMaxOwnUnitAI*/ 0, -1, /*bIgnoreFaster*/ true))
	{
		return;
	}
		
	if (AI_group(UNITAI_ASSAULT_SEA, -1, /*iMaxOwnUnitAI*/ 0, -1, /*bIgnoreFaster*/ true, false, false, /*iMaxPath*/ 3))
	{
		return;
	}

	if (AI_heal(50, 3))
	{
		return;
	}

	if (AI_pillageRange(2))
	{
		return;
	}
	
	if (AI_group(UNITAI_MISSILE_CARRIER_SEA, 1, 1, true))
	{
		return;
	}

	if (AI_group(UNITAI_ASSAULT_SEA, 1, /*iMaxOwnUnitAI*/ 0, /*iMinUnitAI*/ -1, /*bIgnoreFaster*/ true))
	{
		return;
	}
	
	if (AI_group(UNITAI_ASSAULT_SEA, -1, /*iMaxOwnUnitAI*/ 2, /*iMinUnitAI*/ -1, /*bIgnoreFaster*/ true))
	{
		return;
	}
	
	if (AI_group(UNITAI_CARRIER_SEA, -1, /*iMaxOwnUnitAI*/ 2, /*iMinUnitAI*/ -1, /*bIgnoreFaster*/ true))
	{
		return;
	}
	
	if (AI_group(UNITAI_ASSAULT_SEA, -1, /*iMaxOwnUnitAI*/ 4, /*iMinUnitAI*/ -1, /*bIgnoreFaster*/ true))
	{
		return;
	}	

	if (AI_heal())
	{
		return;
	}

	if (AI_travelToUpgradeCity())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_exploreSeaMove()
{
	PROFILE_FUNC();

	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	CvArea* pWaterArea = plot()->waterArea();

	if (!isHuman())
	{
		if (AI_anyAttack(1, 60))
		{
			return;
		}
	}
	
	if (!isHuman() && !isBarbarian()) //XXX move some of this into a function? maybe useful elsewhere
	{
		//Obsolete?
		int iValue = GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), AI_getUnitAIType(), area());
		int iBestValue = GET_PLAYER(getOwnerINLINE()).AI_bestAreaUnitAIValue(AI_getUnitAIType(), area());
		
		if (iValue < iBestValue)
		{
			//Transform
			if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_WORKER_SEA, area()) > 0)
			{
				AI_setUnitAIType(UNITAI_WORKER_SEA);
				return;
			}
			
			if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_PIRATE_SEA, area()) > 0)
			{
				AI_setUnitAIType(UNITAI_PIRATE_SEA);
				return;
			}
			
			if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_MISSIONARY_SEA, area()) > 0)
			{
				AI_setUnitAIType(UNITAI_MISSIONARY_SEA);
				return;
			}
			
			if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_RESERVE_SEA, area()) > 0)
			{
				AI_setUnitAIType(UNITAI_RESERVE_SEA);
				return;
			}
			scrap();
		}		
	}

	if (getDamage() > 0)
	{
		if ((plot()->getFeatureType() == NO_FEATURE) || (GC.getFeatureInfo(plot()->getFeatureType()).getTurnDamage() == 0))
		{
			getGroup()->pushMission(MISSION_HEAL);
			return;
		}
	}

	if (!isHuman())
	{
		if (AI_pillageRange(1))
		{
			return;
		}
	}

	if (AI_exploreRange(4))
	{
		return;
	}

	if (!isHuman())
	{
		if (AI_pillageRange(4))
		{
			return;
		}
	}

	if (AI_explore())
	{
		return;
	}

	if (!isHuman())
	{
		if (AI_pillage())
		{
			return;
		}
	}
	
	if (!isHuman())
	{
		if (AI_travelToUpgradeCity())
		{
			return;
		}
	}

	if (!(isHuman()) && (AI_getUnitAIType() == UNITAI_EXPLORE_SEA))
	{
		pWaterArea = plot()->waterArea();

		if (pWaterArea != NULL)
		{
			if (GET_PLAYER(getOwnerINLINE()).AI_totalWaterAreaUnitAIs(pWaterArea, UNITAI_EXPLORE_SEA) > GET_PLAYER(getOwnerINLINE()).AI_neededExplorers(pWaterArea))
			{
				if (GET_PLAYER(getOwnerINLINE()).calculateUnitCost() > 0)
				{
					scrap();
					return;
				}
			}
		}
	}

	if (AI_patrol())
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_assaultSeaMove()
{
	PROFILE_FUNC();

	FAssert(AI_getUnitAIType() == UNITAI_ASSAULT_SEA);

	bool bEmpty = !getGroup()->hasCargo();
	if (bEmpty)
	{
		if (AI_anyAttack(1, 65))
		{
			return;
		}
		if (AI_anyAttack(1, 40))
		{
			return;
		}
	}
	bool bAttack = false;
	bool bLandWar = false;
	bool bIsCity = plot()->isCity();
	int iTargetStackSize = std::max(4, 1 + (AI_stackOfDoomExtra()));
	int iCargo = getGroup()->getCargo();
	bool bFull = getGroup()->AI_isFull();
	
	AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
	bLandWar = !isBarbarian() && ((eAreaAIType == AREAAI_OFFENSIVE) || (eAreaAIType == AREAAI_DEFENSIVE) || (eAreaAIType == AREAAI_MASSING));
	
	if (bIsCity)
	{
		if (eAreaAIType == AREAAI_ASSAULT)
		{
			if (iCargo >= iTargetStackSize)
			{
				bAttack = true;
			}
		}
		if (!bAttack)
		{
			if (eAreaAIType == AREAAI_ASSAULT && iCargo > 0)
			{
				int iAttackers = GET_PLAYER(getOwnerINLINE()).AI_enemyTargetMissionAIs(MISSIONAI_ASSAULT, getGroup());
				if (iAttackers >= iTargetStackSize)
				{
					if (bFull)
					{
						//Join the attack
						bAttack = true;
					}
				}
			}
			else if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2))
			{		
				if (getGroup()->hasCargo())
				{
					getGroup()->unloadAll();
					getGroup()->pushMission(MISSION_SKIP);
					return;
				}
			}
			else if (bLandWar)
			{
				if (bFull && (eAreaAIType != AREAAI_DEFENSIVE))
				{
					if (AI_assaultSeaTransport(false))
					{
						return;
					}
				}
				else if (iCargo > 0)
				{
					getGroup()->unloadAll();
					getGroup()->pushMission(MISSION_SKIP);
					return;
				}
			}
			else if (GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_LOAD_ASSAULT) > 0)
			{
				if (!bFull)
				{
					getGroup()->pushMission(MISSION_SKIP);
					return;
				}
			}
			else
			{
				if (!bLandWar && iCargo > 0)
				{
					if (AI_group(UNITAI_ASSAULT_SEA))
					{
						return;
					}
				}
			}
		}
	}
	
	if (plot()->getTeam() == getTeam())
	{
		if ((iCargo == 0) && getGroup()->getNumUnits() > 1)
		{
			getGroup()->AI_makeForceSeparate();
		}
	}
	
	if (!bIsCity)
	{
	 	if (plot()->isOwned() && isEnemy(plot()->getTeam()))
		{
			if (iCargo == 0)
			{
				// if we just made a dropoff, bombard the city if we can
				if ((getGroup()->countNumUnitAIType(UNITAI_ATTACK_SEA) + getGroup()->countNumUnitAIType(UNITAI_RESERVE_SEA)) > 0)
				{
					bool bMissionPushed = false;
					
					if (AI_seaBombardRange(1))
					{
						bMissionPushed = true;
					}

					CvSelectionGroup* pOldGroup = getGroup();

					//Release any Warships to finish the job.
					getGroup()->AI_seperateAI(UNITAI_ATTACK_SEA);
					getGroup()->AI_seperateAI(UNITAI_RESERVE_SEA);
					
/************************************************************************************************/
/* UNOFFICIAL_PATCH                       05/11/09                                jdog5000      */
/*                                                                                              */
/* Bugfix                                                                                       */
/************************************************************************************************/
/* original bts code
					if (pOldGroup == getGroup() && getUnitType() == UNITAI_ASSAULT_SEA)
					{
						if (AI_retreatToCity(true))
						{
							bMissionPushed = true;
						}
					}
*/
					// Fixed bug in next line with checking unit type instead of unit AI
					if (pOldGroup == getGroup() && AI_getUnitAIType() == UNITAI_ASSAULT_SEA)
					{
						// Need to be sure all units can move
						if( getGroup()->canAllMove() )
						{
							if (AI_retreatToCity(true))
							{
								bMissionPushed = true;
							}
						}
					}
/************************************************************************************************/
/* UNOFFICIAL_PATCH                        END                                                  */
/************************************************************************************************/

					if (bMissionPushed)
					{
						return;
					}
				}
			}	
		}
	
		if ((iCargo > iTargetStackSize) || bFull)
		{
			bAttack = true;		
		}
	}
	
	if (isBarbarian())
	{
		if (getGroup()->isFull())
		{
			if (AI_assaultSeaTransport(false))
			{
				return;
			}
		}
		else
		{
			if (AI_pickup(UNITAI_ATTACK_CITY))
			{
				return;
			}

			if (AI_pickup(UNITAI_ATTACK))
			{
				return;
			}
		}
	}
	else
	{
		bool bAttackBarbarian = false;

		if (GET_TEAM(getTeam()).getAtWarCount(true) == 0)
		{
			bAttackBarbarian = true;
		}
		
		if (bAttack)
		{
			FAssert(getGroup()->hasCargo());
			if (AI_assaultSeaTransport(bAttackBarbarian))
			{
				return;
			}
		}
	}
	
	if (bFull)
	{
		if (AI_group(UNITAI_ASSAULT_SEA, -1, /*iMaxOwnUnitAI*/ -1, -1, true))
		{
			return;
		}
	}
	else
	{
		if (AI_pickup(UNITAI_ATTACK_CITY))
		{
			return;
		}

		if (AI_pickup(UNITAI_ATTACK))
		{
			return;
		}
		
		if (AI_pickup(UNITAI_COUNTER))
		{
			return;
		}
	}
		
	// if we are in a city, and at/preparing land war, and we have cargo, unload, even if full, since AI_assaultSeaTransport already had its chance
	if (bIsCity && bLandWar && getGroup()->hasCargo())
	{
		getGroup()->unloadAll();
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}

	if (AI_retreatToCity(true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_settlerSeaMove()
{
	PROFILE_FUNC();
	
	bool bEmpty = !getGroup()->hasCargo();
	if (bEmpty)
	{
		if (AI_anyAttack(1, 65))
		{
			return;
		}
		if (AI_anyAttack(1, 40))
		{
			return;
		}		
	}
	
	int iSettlerCount = getUnitAICargo(UNITAI_SETTLE);
	int iWorkerCount = getUnitAICargo(UNITAI_WORKER);

	if ((iSettlerCount > 0) && (isFull() ||
			((getUnitAICargo(UNITAI_CITY_DEFENSE) > 0) &&
			 (getUnitAICargo(UNITAI_WORKER) > 0) &&
			 (GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_LOAD_SETTLER) == 0))))
	{
		if (AI_settlerSeaTransport())
		{
			return;
		}
	}
	else if ((getTeam() != plot()->getTeam()) && bEmpty)
	{
		if (AI_pillageRange(3))
		{
			return;
		}
	}
	
	if (plot()->isCity() && !hasCargo())
	{
		AreaAITypes eAreaAI = area()->getAreaAIType(getTeam());
		if ((eAreaAI == AREAAI_ASSAULT) || (eAreaAI == AREAAI_ASSAULT_MASSING))
		{
			CvArea* pWaterArea = plot()->waterArea();
			FAssert(pWaterArea != NULL);
			if (pWaterArea != NULL)
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_totalWaterAreaUnitAIs(pWaterArea, UNITAI_SETTLER_SEA) > 1)
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_unitValue(getUnitType(), UNITAI_ASSAULT_SEA, pWaterArea) > 0)
					{
						AI_setUnitAIType(UNITAI_ASSAULT_SEA);
						AI_assaultSeaMove();
						return;
					}
				}
			}
		}
	}
	
	if ((iWorkerCount > 0)
		&& GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_LOAD_SETTLER) == 0)
	{
		if (isFull() || (iSettlerCount == 0))
		{
			if (AI_settlerSeaFerry())
			{
				return;
			}
		}
	}
	
	if (AI_pickup(UNITAI_SETTLE))
	{
		return;
	}
	
	if ((GC.getGame().getGameTurn() - getGameTurnCreated()) < 8)
	{
		if ((plot()->getPlotCity() == NULL) || GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(plot()->area(), UNITAI_SETTLE) == 0)
		{
			if (AI_explore())
			{
				return;
			}
		}
	}
	

	if (AI_pickup(UNITAI_WORKER))
	{
		return;
	}
		
	if (AI_retreatToCity(true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_missionarySeaMove()
{
	PROFILE_FUNC();

	if (getUnitAICargo(UNITAI_MISSIONARY) > 0)
	{
		if (AI_specialSeaTransportMissionary())
		{
			return;
		}
	}
	else if (!(getGroup()->hasCargo()))
	{
		if (AI_pillageRange(4))
		{
			return;
		}
	}

	if (AI_pickup(UNITAI_MISSIONARY))
	{
		return;
	}
	
	if (AI_explore())
	{
		return;
	}

	if (AI_retreatToCity(true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_spySeaMove()
{
	PROFILE_FUNC();

	CvCity* pCity;

	if (getUnitAICargo(UNITAI_SPY) > 0)
	{
		if (AI_specialSeaTransportSpy())
		{
			return;
		}

		pCity = plot()->getPlotCity();

		if (pCity != NULL)
		{
			if (pCity->getOwnerINLINE() == getOwnerINLINE())
			{
				getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_ATTACK_SPY, pCity->plot());
				return;
			}
		}
	}
	else if (!(getGroup()->hasCargo()))
	{
		if (AI_pillageRange(5))
		{
			return;
		}
	}

	if (AI_pickup(UNITAI_SPY))
	{
		return;
	}

	if (AI_retreatToCity(true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_carrierSeaMove()
{
	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	if (AI_heal(50))
	{
		return;
	}

	if (!isEnemy(plot()->getTeam()))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(this, MISSIONAI_GROUP) > 0)
		{
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
	}
	else
	{
		if (AI_seaBombardRange(1))
		{
			return;
		}
	}
	
	if (AI_group(UNITAI_CARRIER_SEA, -1, /*iMaxOwnUnitAI*/ 1))
	{
		return;
	}

	if (getGroup()->countNumUnitAIType(UNITAI_ATTACK_SEA) + getGroup()->countNumUnitAIType(UNITAI_ESCORT_SEA) == 0)
	{
		if (plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE())
		{
			getGroup()->pushMission(MISSION_SKIP);
			return;
		}
		if (AI_retreatToCity())
		{
			return;
		}
	}
		
	if (getCargo() > 0)
	{
		if (AI_carrierSeaTransport())
		{
			return;
		}

		if (AI_blockade())
		{
			return;
		}

		if (AI_shadow(UNITAI_ASSAULT_SEA))
		{
			return;
		}
	}
	
	if (AI_travelToUpgradeCity())
	{
		return;
	}

	if (AI_retreatToCity(true))
	{
		return;
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_missileCarrierSeaMove()
{
	bool bIsStealth = (getInvisibleType() != NO_INVISIBLE);

	if (AI_seaRetreatFromCityDanger())
	{
		return;
	}

	if (plot()->isCity() && plot()->getTeam() == getTeam())
	{
		if (AI_heal())
		{
			return;
		}
	}
	
	if (((plot()->getTeam() != getTeam()) && getGroup()->hasCargo()) || getGroup()->AI_isFull())
	{
		if (bIsStealth)
		{
			if (AI_carrierSeaTransport())
			{
				return;
			}
		}
		else
		{
			if (AI_shadow(UNITAI_ASSAULT_SEA, 1, 50))
			{
				return;
			}
			
			if (AI_carrierSeaTransport())
			{
				return;
			}
		}
	}
//	if (AI_pickup(UNITAI_ICBM))
//	{
//		return;
//	}
//	
//	if (AI_pickup(UNITAI_MISSILE_AIR))
//	{
//		return;
//	}
	if (AI_retreatToCity())
	{
		return;
	}
	
	getGroup()->pushMission(MISSION_SKIP);
}


void CvUnitAI::AI_attackAirMove()
{
	if (AI_airRetreatFromCityDanger())
	{
		return;
	}

	if (AI_airAttackDamagedSkip())
	{
		return;
	}

	if (getDamage() > 0)
	{
		if (AI_airBombPlots())
		{
			return;
		}
		if (AI_airStrike())
		{
			return;
		}
	}

	CvPlayerAI& kPlayer = GET_PLAYER(getOwnerINLINE());
	CvArea* pArea = area();
	int iAttackValue = kPlayer.AI_unitValue(getUnitType(), UNITAI_ATTACK_AIR, pArea);
	int iCarrierValue = kPlayer.AI_unitValue(getUnitType(), UNITAI_CARRIER_AIR, pArea);
	if (iCarrierValue > 0)
	{
		int iCarriers = kPlayer.AI_totalUnitAIs(UNITAI_CARRIER_SEA);
		if (iCarriers > 0)
		{
			UnitTypes eBestCarrierUnit = NO_UNIT;  
			kPlayer.AI_bestAreaUnitAIValue(UNITAI_CARRIER_SEA, NULL, &eBestCarrierUnit);
			if (eBestCarrierUnit != NO_UNIT)
			{
				int iCarrierAirNeeded = iCarriers * GC.getUnitInfo(eBestCarrierUnit).getCargoSpace();
				if (kPlayer.AI_totalUnitAIs(UNITAI_CARRIER_AIR) < iCarrierAirNeeded)
				{
					AI_setUnitAIType(UNITAI_CARRIER_AIR);
					getGroup()->pushMission(MISSION_SKIP);
					return;		
				}
			}
		}
	}
	
	int iDefenseValue = kPlayer.AI_unitValue(getUnitType(), UNITAI_DEFENSE_AIR, pArea);
	if (iDefenseValue > iAttackValue)
	{
		if (kPlayer.AI_bestAreaUnitAIValue(UNITAI_ATTACK_AIR, pArea) > iAttackValue)
		{
			AI_setUnitAIType(UNITAI_DEFENSE_AIR);
			getGroup()->pushMission(MISSION_SKIP);
			return;	
		}
	}


	if (AI_airBombDefenses())
	{
		return;
	}

	if (GC.getGameINLINE().getSorenRandNum(4, "AI Air Attack Move") == 0)
	{
		if (AI_airBombPlots())
		{
			return;
		}
	}

	if (AI_airStrike())
	{
		return;
	}
	
	if (canAirAttack())
	{
		if (AI_airOffensiveCity())
		{
			return;
		}
	}
	
	if (canRecon(plot()))
	{
		if (AI_exploreAir())
		{
			return;
		}
	}

	if (canAirDefend())
	{
		getGroup()->pushMission(MISSION_AIRPATROL);
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_defenseAirMove()
{
	if (AI_airRetreatFromCityDanger())
	{
		return;
	}

	if (AI_airAttackDamagedSkip())
	{
		return;
	}
	
	if ((GC.getGameINLINE().getSorenRandNum(2, "AI Air Defense Move") == 0))
	{
		CvCity* pCity = plot()->getPlotCity();

		if ((pCity != NULL) && pCity->AI_isDanger())
		{
			if (AI_airStrike())
			{
				return;
			}
		}
		else
		{
			if (AI_airBombDefenses())
			{
				return;
			}

			if (AI_airStrike())
			{
				return;
			}
			
			if (AI_getBirthmark() % 2 == 0)
			{
				if (AI_airBombPlots())
				{
					return;
				}
			}
		}

		if (AI_travelToUpgradeCity())
		{
			return;
		}
	}

	bool bNoWar = (GET_TEAM(getTeam()).getAtWarCount(false) == 0);
	
	if (canRecon(plot()))
	{
		if (GC.getGame().getSorenRandNum(bNoWar ? 2 : 4, "AI defensive air recon") == 0)
		{
			if (AI_exploreAir())
			{
				return;
			}
		}
	}
	
	if (AI_airDefensiveCity())
	{
		return;
	}

	if (canAirDefend())
	{
		getGroup()->pushMission(MISSION_AIRPATROL);
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_carrierAirMove()
{
	// XXX maybe protect land troops?

	if (getDamage() > 0)
	{
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}

	if (isCargo())
	{
		int iRand = GC.getGameINLINE().getSorenRandNum(3, "AI Air Carrier Move");
		
		if (iRand == 2 && canAirDefend())
		{
			getGroup()->pushMission(MISSION_AIRPATROL);
			return;
		}
		else if (AI_airBombDefenses())
		{
			return;
		}
		else if (iRand == 1)
		{
			if (AI_airBombPlots())
			{
				return;
			}
			
			if (AI_airStrike())
			{
				return;
			}
		}
		else
		{
			if (AI_airStrike())
			{
				return;
			}
			
			if (AI_airBombPlots())
			{
				return;
			}
		}

		if (AI_travelToUpgradeCity())
		{
			return;
		}

		if (canAirDefend())
		{
			getGroup()->pushMission(MISSION_AIRPATROL);
			return;
		}
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}

	if (AI_airCarrier())
	{
		return;
	}

	if (AI_airDefensiveCity())
	{
		return;
	}

	if (canAirDefend())
	{
		getGroup()->pushMission(MISSION_AIRPATROL);
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_missileAirMove()
{
	CvCity* pCity = plot()->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->AI_isDanger())
		{
			if (!(pCity->AI_isDefended()))
			{
				if (AI_airOffensiveCity())
				{
					return;
				}
			}
		}
	}
	
	if (isCargo())
	{
		int iRand = GC.getGameINLINE().getSorenRandNum(3, "AI Air Missile plot bombing");
		if (iRand != 0)
		{
			if (AI_airBombPlots())
			{
				return;
			}
		}

		iRand = GC.getGameINLINE().getSorenRandNum(3, "AI Air Missile Carrier Move");
		if (iRand == 0)
		{
			if (AI_airBombDefenses())
			{
				return;
			}
			
			if (AI_airStrike())
			{
				return;
			}
		}
		else
		{	
			if (AI_airStrike())
			{
				return;
			}
			
			if (AI_airBombDefenses())
			{
				return;
			}
		}
		
		if (AI_airBombPlots())
		{
			return;
		}
		
		getGroup()->pushMission(MISSION_SKIP);
		return;
	}
	
	if (AI_airStrike())
	{
		return;
	}
	
	if (AI_missileLoad(UNITAI_MISSILE_CARRIER_SEA))
	{
		return;
	}
	
	if (AI_missileLoad(UNITAI_RESERVE_SEA, 1))
	{
		return;
	}
	
	if (AI_missileLoad(UNITAI_ATTACK_SEA, 1))
	{
		return;
	}

	if (AI_airBombDefenses())
	{
		return;
	}

	if (!isCargo())
	{
		if (AI_airOffensiveCity())
		{
			return;
		}
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_networkAutomated()
{
	FAssertMsg(canBuildRoute(), "canBuildRoute is expected to be true");

	if (!(getGroup()->canDefend()))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot()))
		{
			if (AI_retreatToCity()) // XXX maybe not do this??? could be working productively somewhere else...
			{
				return;
			}
		}
	}

	if (AI_improveBonus(20))
	{
		return;
	}

	if (AI_improveBonus(10))
	{
		return;
	}

	if (AI_connectBonus())
	{
		return;
	}

	if (AI_connectCity())
	{
		return;
	}

	if (AI_improveBonus())
	{
		return;
	}

	// PAE: disabled
	/*
	if (AI_routeTerritory(true))
	{
		return;
	}
	*/

	if (AI_connectBonus(false))
	{
		return;
	}

	// PAE: disabled
	/*
	if (AI_routeCity())
	{
		return;
	}

	if (AI_routeTerritory())
	{
		return;
	}
	*/
	
	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


void CvUnitAI::AI_cityAutomated()
{
	CvCity* pCity;

	if (!(getGroup()->canDefend()))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot()))
		{
			if (AI_retreatToCity()) // XXX maybe not do this??? could be working productively somewhere else...
			{
				return;
			}
		}
	}

	pCity = NULL;

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		pCity = plot()->getWorkingCity();
	}

	if (pCity == NULL)
	{
		pCity = GC.getMapINLINE().findCity(getX_INLINE(), getY_INLINE(), getOwnerINLINE()); // XXX do team???
	}

	if (pCity != NULL)
	{
		if (AI_improveCity(pCity))
		{
			return;
		}
	}

	if (AI_retreatToCity())
	{
		return;
	}

	if (AI_safety())
	{
		return;
	}

	getGroup()->pushMission(MISSION_SKIP);
	return;
}


// XXX make sure we include any new UnitAITypes...
int CvUnitAI::AI_promotionValue(PromotionTypes ePromotion)
{
	int iValue;
	int iTemp;
	int iExtra;
	int iI;

	iValue = 0;

	if (GC.getPromotionInfo(ePromotion).isLeader())
	{
		// Don't consume the leader as a regular promotion
		return 0;
	}

	if (GC.getPromotionInfo(ePromotion).isBlitz())
	{
		if ((AI_getUnitAIType() == UNITAI_RESERVE  && baseMoves() > 1) || 
			AI_getUnitAIType() == UNITAI_PARADROP)
		{
			iValue += 10;
		}
		else
		{
			iValue += 2;
		}
	}

	if (GC.getPromotionInfo(ePromotion).isAmphib())
	{
		if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			  (AI_getUnitAIType() == UNITAI_ATTACK_CITY))
		{
			iValue += 5;
		}
		else
		{
			iValue++;
		}
	}

	if (GC.getPromotionInfo(ePromotion).isRiver())
	{
		if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			  (AI_getUnitAIType() == UNITAI_ATTACK_CITY))
		{
			iValue += 5;
		}
		else
		{
			iValue++;
		}
	}

	if (GC.getPromotionInfo(ePromotion).isEnemyRoute())
	{
		if (AI_getUnitAIType() == UNITAI_PILLAGE)
		{
			iValue += 40;
		}
		else if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			       (AI_getUnitAIType() == UNITAI_ATTACK_CITY))
		{
			iValue += 20;
		}
		else if (AI_getUnitAIType() == UNITAI_PARADROP)
		{
			iValue += 10;
		}
		else
		{
			iValue += 4;
		}
	}

	if (GC.getPromotionInfo(ePromotion).isAlwaysHeal())
	{
		if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			  (AI_getUnitAIType() == UNITAI_ATTACK_CITY) ||
				(AI_getUnitAIType() == UNITAI_PILLAGE) ||
				(AI_getUnitAIType() == UNITAI_COUNTER) ||
				(AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
				(AI_getUnitAIType() == UNITAI_PIRATE_SEA) ||
				(AI_getUnitAIType() == UNITAI_ESCORT_SEA) ||
				(AI_getUnitAIType() == UNITAI_PARADROP))
		{
			iValue += 10;
		}
		else
		{
			iValue += 8;
		}
	}

	if (GC.getPromotionInfo(ePromotion).isHillsDoubleMove())
	{
		if (AI_getUnitAIType() == UNITAI_EXPLORE)
		{
			iValue += 200; // PAE, BTS: 20
		}
		else
		{
			iValue += 100; // PAE, BTS: 10
		}
	}

	if (GC.getPromotionInfo(ePromotion).isImmuneToFirstStrikes() 
		&& !immuneToFirstStrikes())
	{
		if ((AI_getUnitAIType() == UNITAI_ATTACK_CITY))
		{
			iValue += 12;
		}
		else if ((AI_getUnitAIType() == UNITAI_ATTACK))
		{
			iValue += 8;
		}
		else
		{
			iValue += 4;
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getVisibilityChange();
	if ((AI_getUnitAIType() == UNITAI_EXPLORE_SEA) || 
		(AI_getUnitAIType() == UNITAI_EXPLORE))
	{
		iValue += (iTemp * 40);
	}
	else if (AI_getUnitAIType() == UNITAI_PIRATE_SEA) 
	{
		iValue += (iTemp * 20);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getMovesChange();
	if ((AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
		(AI_getUnitAIType() == UNITAI_PIRATE_SEA) ||
		  (AI_getUnitAIType() == UNITAI_RESERVE_SEA) ||
		  (AI_getUnitAIType() == UNITAI_ESCORT_SEA) ||
			(AI_getUnitAIType() == UNITAI_EXPLORE_SEA) ||
			(AI_getUnitAIType() == UNITAI_ASSAULT_SEA) ||
			(AI_getUnitAIType() == UNITAI_SETTLER_SEA) ||
			(AI_getUnitAIType() == UNITAI_PILLAGE) ||
			(AI_getUnitAIType() == UNITAI_ATTACK) ||
			(AI_getUnitAIType() == UNITAI_PARADROP))
	{
		iValue += (iTemp * 20);
	}
	else
	{
		iValue += (iTemp * 4);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getMoveDiscountChange();
	if (AI_getUnitAIType() == UNITAI_PILLAGE)
	{
		iValue += (iTemp * 10);
	}
	else
	{
		iValue += (iTemp * 2);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getAirRangeChange();
	if (AI_getUnitAIType() == UNITAI_ATTACK_AIR ||
		AI_getUnitAIType() == UNITAI_CARRIER_AIR)
	{
		iValue += (iTemp * 20);
	}
	else if (AI_getUnitAIType() == UNITAI_DEFENSE_AIR)
	{
		iValue += (iTemp * 10);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getInterceptChange();
	if (AI_getUnitAIType() == UNITAI_DEFENSE_AIR)
	{
		iValue += (iTemp * 3);
	}
	else if (AI_getUnitAIType() == UNITAI_CITY_SPECIAL || AI_getUnitAIType() == UNITAI_CARRIER_AIR)
	{
		iValue += (iTemp * 2);
	}
	else
	{
		iValue += (iTemp / 10);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getEvasionChange();
	if (AI_getUnitAIType() == UNITAI_ATTACK_AIR || AI_getUnitAIType() == UNITAI_CARRIER_AIR)
	{
		iValue += (iTemp * 3);
	}
	else
	{
		iValue += (iTemp / 10);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getFirstStrikesChange() * 2;
	iTemp += GC.getPromotionInfo(ePromotion).getChanceFirstStrikesChange();
	if ((AI_getUnitAIType() == UNITAI_RESERVE) ||
		  (AI_getUnitAIType() == UNITAI_COUNTER) ||
			(AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
			(AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
			(AI_getUnitAIType() == UNITAI_CITY_SPECIAL) ||
			(AI_getUnitAIType() == UNITAI_ATTACK))
	{
		iTemp *= 8;
		iExtra = getExtraChanceFirstStrikes() + getExtraFirstStrikes() * 2;
		iTemp *= 100 + iExtra * 15;
		iTemp /= 100;
		iValue += iTemp;
	}
	else
	{
		iValue += (iTemp * 5);
	}


	iTemp = GC.getPromotionInfo(ePromotion).getWithdrawalChange();
	if (iTemp != 0)
	{
		iExtra = (m_pUnitInfo->getWithdrawalProbability() + (getExtraWithdrawal() * 4));
		iTemp *= (100 + iExtra);
		iTemp /= 100;
		if ((AI_getUnitAIType() == UNITAI_ATTACK_CITY))
		{
			iValue += (iTemp * 4) / 3;
		}
		else if ((AI_getUnitAIType() == UNITAI_COLLATERAL) ||
			  (AI_getUnitAIType() == UNITAI_RESERVE) ||
			  (AI_getUnitAIType() == UNITAI_RESERVE_SEA) ||
			  getLeaderUnitType() != NO_UNIT)
		{
			iValue += iTemp * 1;
		}
		else
		{
			iValue += (iTemp / 4);
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getCollateralDamageChange();
	if (iTemp != 0)
	{
		iExtra = (getExtraCollateralDamage());//collateral has no strong synergy (not like retreat)
		iTemp *= (100 + iExtra);
		iTemp /= 100;
		
		if (AI_getUnitAIType() == UNITAI_COLLATERAL)
		{
			iValue += (iTemp * 1);
		}
		else if (AI_getUnitAIType() == UNITAI_ATTACK_CITY)
		{
			iValue += ((iTemp * 2) / 3);
		}
		else
		{
			iValue += (iTemp / 8);
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getBombardRateChange();
	if (AI_getUnitAIType() == UNITAI_ATTACK_CITY)
	{
		iValue += (iTemp * 2);
	}
	else
	{
		iValue += (iTemp / 8);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getEnemyHealChange();	
	if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
		(AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
		(AI_getUnitAIType() == UNITAI_PARADROP) ||
		(AI_getUnitAIType() == UNITAI_PIRATE_SEA))
	{
		iValue += (iTemp / 4);
	}
	else
	{
		iValue += (iTemp / 8);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getNeutralHealChange();
	iValue += (iTemp / 8);

	iTemp = GC.getPromotionInfo(ePromotion).getFriendlyHealChange();
	if ((AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
		  (AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
		  (AI_getUnitAIType() == UNITAI_CITY_SPECIAL))
	{
		iValue += (iTemp / 4);
	}
	else
	{
		iValue += (iTemp / 8);
	}


    if (getDamage() > 0)
    {
        iTemp = GC.getPromotionInfo(ePromotion).getSameTileHealChange() + getSameTileHeal();
        iExtra = getSameTileHeal();
        
        iTemp *= (100 + iExtra * 5);
        iTemp /= 100;
        
        if (iTemp > 0)
        {
            if (healRate(plot()) < iTemp)
            {
                iValue += iTemp * ((getGroup()->getNumUnits() > 4) ? 4 : 2);
            }
            else
            {
                iValue += (iTemp / 8);
            }
        }

        iTemp = GC.getPromotionInfo(ePromotion).getAdjacentTileHealChange();
        iExtra = getAdjacentTileHeal();
        iTemp *= (100 + iExtra * 5);
        iTemp /= 100;
        if (getSameTileHeal() >= iTemp)
        {
            iValue += (iTemp * ((getGroup()->getNumUnits() > 9) ? 4 : 2));
        }
        else
        {
            iValue += (iTemp / 4);
        }
    }

	// try to use Warlords to create super-medic units
	if (GC.getPromotionInfo(ePromotion).getAdjacentTileHealChange() > 0 || GC.getPromotionInfo(ePromotion).getSameTileHealChange() > 0)
	{
		PromotionTypes eLeader = NO_PROMOTION;
		for (iI = 0; iI < GC.getNumPromotionInfos(); iI++)
		{
			if (GC.getPromotionInfo((PromotionTypes)iI).isLeader())
			{
				eLeader = (PromotionTypes)iI;
			}
		}
		
		if (isHasPromotion(eLeader) && eLeader != NO_PROMOTION)
		{
			iValue += GC.getPromotionInfo(ePromotion).getAdjacentTileHealChange() + GC.getPromotionInfo(ePromotion).getSameTileHealChange();
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getCombatPercent();
	if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
		(AI_getUnitAIType() == UNITAI_COUNTER) ||
		(AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
		  (AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
		  (AI_getUnitAIType() == UNITAI_RESERVE_SEA) ||
			(AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
			(AI_getUnitAIType() == UNITAI_PARADROP) ||
			(AI_getUnitAIType() == UNITAI_PIRATE_SEA) ||
			(AI_getUnitAIType() == UNITAI_RESERVE_SEA) ||
			(AI_getUnitAIType() == UNITAI_ESCORT_SEA) ||
			(AI_getUnitAIType() == UNITAI_CARRIER_SEA) ||
			(AI_getUnitAIType() == UNITAI_ATTACK_AIR) ||
			(AI_getUnitAIType() == UNITAI_CARRIER_AIR))
	{
		iValue += (iTemp * 2);
	}
	else
	{
		iValue += (iTemp * 1);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getCityAttackPercent();
	if (iTemp != 0)
	{
		if (m_pUnitInfo->getUnitAIType(UNITAI_ATTACK) || m_pUnitInfo->getUnitAIType(UNITAI_ATTACK_CITY) || m_pUnitInfo->getUnitAIType(UNITAI_ATTACK_CITY_LEMMING))
		{
			iExtra = (m_pUnitInfo->getCityAttackModifier() + (getExtraCityAttackPercent() * 2));
			iTemp *= (100 + iExtra);
			iTemp /= 100;
			if (AI_getUnitAIType() == UNITAI_ATTACK_CITY)
			{
				iValue += (iTemp * 1);
			}
			else 
			{
				iValue -= iTemp / 4;
			}
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getCityDefensePercent();
	if (iTemp != 0)
	{
		if ((AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
			  (AI_getUnitAIType() == UNITAI_CITY_SPECIAL))
		{
			iExtra = m_pUnitInfo->getCityDefenseModifier() + (getExtraCityDefensePercent() * 2);
			iValue += ((iTemp * (100 + iExtra)) / 100);
		}
		else
		{
			iValue += (iTemp / 4);
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getHillsAttackPercent();
	if (iTemp != 0)
	{
		iExtra = getExtraHillsAttackPercent();
		iTemp *= (100 + iExtra * 2);
		iTemp /= 100;
		if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			(AI_getUnitAIType() == UNITAI_COUNTER))
		{
			iValue += (iTemp / 4);
		}
		else
		{
			iValue += (iTemp / 16);
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getHillsDefensePercent();
	if (iTemp != 0)
	{
		iExtra = (m_pUnitInfo->getHillsDefenseModifier() + (getExtraHillsDefensePercent() * 2)); 
		iTemp *= (100 + iExtra);
		iTemp /= 100;
		if (AI_getUnitAIType() == UNITAI_CITY_DEFENSE)
		{
			if (plot()->isCity() && plot()->isHills())
			{
				iValue += (iTemp * 4) / 3;
			}
		}
		else if (AI_getUnitAIType() == UNITAI_COUNTER)
		{
			if (plot()->isHills())
			{
				iValue += (iTemp / 4);
			}
			else
			{
				iValue++;
			}
		}
		else
		{
			iValue += (iTemp / 16);
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getRevoltProtection();
	if ((AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
		(AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
		(AI_getUnitAIType() == UNITAI_CITY_SPECIAL))
	{
		if (iTemp > 0)
		{
			PlayerTypes eOwner = plot()->calculateCulturalOwner();
			if (eOwner != NO_PLAYER && GET_PLAYER(eOwner).getTeam() != GET_PLAYER(getOwnerINLINE()).getTeam())
			{
				iValue += (iTemp / 2);
			}
		}
	}

	iTemp = GC.getPromotionInfo(ePromotion).getCollateralDamageProtection();
	if ((AI_getUnitAIType() == UNITAI_CITY_DEFENSE) ||
		(AI_getUnitAIType() == UNITAI_CITY_COUNTER) ||
		(AI_getUnitAIType() == UNITAI_CITY_SPECIAL))
	{
		iValue += (iTemp / 3);
	}
	else if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
		(AI_getUnitAIType() == UNITAI_COUNTER))
	{
		iValue += (iTemp / 4);
	}
	else
	{
		iValue += (iTemp / 8);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getPillageChange();
	if (AI_getUnitAIType() == UNITAI_PILLAGE ||
		AI_getUnitAIType() == UNITAI_ATTACK_SEA ||
		AI_getUnitAIType() == UNITAI_PIRATE_SEA)
	{
		iValue += (iTemp / 4);
	}
	else
	{
		iValue += (iTemp / 16);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getUpgradeDiscount();
	iValue += (iTemp / 16);

	iTemp = GC.getPromotionInfo(ePromotion).getExperiencePercent();
	if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
		(AI_getUnitAIType() == UNITAI_ATTACK_SEA) ||
		(AI_getUnitAIType() == UNITAI_PIRATE_SEA) ||
		(AI_getUnitAIType() == UNITAI_RESERVE_SEA) ||
		(AI_getUnitAIType() == UNITAI_ESCORT_SEA) ||
		(AI_getUnitAIType() == UNITAI_CARRIER_SEA) ||
		(AI_getUnitAIType() == UNITAI_MISSILE_CARRIER_SEA))
	{
		iValue += (iTemp * 1);
	}
	else
	{
		iValue += (iTemp / 2);
	}

	iTemp = GC.getPromotionInfo(ePromotion).getKamikazePercent();
	if (AI_getUnitAIType() == UNITAI_ATTACK_CITY)
	{
		iValue += (iTemp / 16);
	}
	else
	{
		iValue += (iTemp / 64);
	}

	for (iI = 0; iI < GC.getNumTerrainInfos(); iI++)
	{
		iTemp = GC.getPromotionInfo(ePromotion).getTerrainAttackPercent(iI);
		if (iTemp != 0)
		{
			iExtra = getExtraTerrainAttackPercent((TerrainTypes)iI);
			iTemp *= (100 + iExtra * 2);
			iTemp /= 100;
			if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
				(AI_getUnitAIType() == UNITAI_COUNTER))
			{
				iValue += (iTemp / 4);
			}
			else
			{
				iValue += (iTemp / 16);
			}
		}

		iTemp = GC.getPromotionInfo(ePromotion).getTerrainDefensePercent(iI);
		if (iTemp != 0)
		{
			iExtra =  getExtraTerrainDefensePercent((TerrainTypes)iI);
			iTemp *= (100 + iExtra);
			iTemp /= 100;
			if (AI_getUnitAIType() == UNITAI_COUNTER)
			{
				if (plot()->getTerrainType() == (TerrainTypes)iI)
				{
					iValue += (iTemp / 4);
				}
				else
				{
					iValue++;
				}
			}
			else
			{
				iValue += (iTemp / 16);
			}
		}

		if (GC.getPromotionInfo(ePromotion).getTerrainDoubleMove(iI))
		{
			if (AI_getUnitAIType() == UNITAI_EXPLORE)
			{
				iValue += 20;
			}
			else if ((AI_getUnitAIType() == UNITAI_ATTACK) || (AI_getUnitAIType() == UNITAI_PILLAGE))
			{
				iValue += 100; // PAE, BTS: 10
			}
			else
			{
				iValue += 1;
			}
		}
	}

	for (iI = 0; iI < GC.getNumFeatureInfos(); iI++)
	{
		iTemp = GC.getPromotionInfo(ePromotion).getFeatureAttackPercent(iI);
		if (iTemp != 0)
		{
			iExtra = getExtraFeatureAttackPercent((FeatureTypes)iI);
			iTemp *= (100 + iExtra * 2);
			iTemp /= 100;
			if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
				(AI_getUnitAIType() == UNITAI_COUNTER))
			{
				iValue += (iTemp / 4);
			}
			else
			{
				iValue += (iTemp / 16);
			}
		}

		iTemp = GC.getPromotionInfo(ePromotion).getFeatureDefensePercent(iI);;
		if (iTemp != 0)
		{
			iExtra = getExtraFeatureDefensePercent((FeatureTypes)iI);
			iTemp *= (100 + iExtra * 2);
			iTemp /= 100;
			
			if (!noDefensiveBonus())
			{
				if (AI_getUnitAIType() == UNITAI_COUNTER)
				{
					if (plot()->getFeatureType() == (FeatureTypes)iI)
					{
						iValue += (iTemp / 4);
					}
					else
					{
						iValue++;
					}
				}
				else
				{
					iValue += (iTemp / 16);
				}
			}
		}

		if (GC.getPromotionInfo(ePromotion).getFeatureDoubleMove(iI))
		{
			if (AI_getUnitAIType() == UNITAI_EXPLORE)
			{
				iValue += 200; // PAE, BTS: 20
			}
			else if ((AI_getUnitAIType() == UNITAI_ATTACK) || (AI_getUnitAIType() == UNITAI_PILLAGE))
			{
				iValue += 100; // PAE, BTS: 10
			}
			else
			{
			    iValue += 1;
			}
		}
	}

    int iOtherCombat = 0; 
    int iSameCombat = 0;
    
    for (iI = 0; iI < GC.getNumUnitCombatInfos(); iI++)
    {
        if ((UnitCombatTypes)iI == getUnitCombatType())
        {
            iSameCombat += unitCombatModifier((UnitCombatTypes)iI);
        }
        else
        {
            iOtherCombat += unitCombatModifier((UnitCombatTypes)iI);
        }
    }

	for (iI = 0; iI < GC.getNumUnitCombatInfos(); iI++)
	{
		iTemp = GC.getPromotionInfo(ePromotion).getUnitCombatModifierPercent(iI);
		int iCombatWeight = 0;
        //Fighting their own kind
        if ((UnitCombatTypes)iI == getUnitCombatType())
        {
            if (iSameCombat >= iOtherCombat)
            {
                iCombatWeight = 70;//"axeman takes formation"
            }
            else
            {
                iCombatWeight = 30;
            }
        }
        else
        {
            //fighting other kinds
            if (unitCombatModifier((UnitCombatTypes)iI) > 10)
            {
                iCombatWeight = 70;//"spearman takes formation"
            }
            else
            {
                iCombatWeight = 30;
            }
        }

		iCombatWeight *= GET_PLAYER(getOwnerINLINE()).AI_getUnitCombatWeight((UnitCombatTypes)iI);
		iCombatWeight /= 100;		
		
		if ((AI_getUnitAIType() == UNITAI_COUNTER) || (AI_getUnitAIType() == UNITAI_CITY_COUNTER))
		{
		    iValue += (iTemp * iCombatWeight) / 50;
		}
		else if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			       (AI_getUnitAIType() == UNITAI_RESERVE))
		{
			iValue += (iTemp * iCombatWeight) / 100;
		}
		else
		{
			iValue += (iTemp * iCombatWeight) / 200;
		}
	}

	for (iI = 0; iI < NUM_DOMAIN_TYPES; iI++)
	{
		//WTF? why float and cast to int?
		//iTemp = ((int)((GC.getPromotionInfo(ePromotion).getDomainModifierPercent(iI) + getExtraDomainModifier((DomainTypes)iI)) * 100.0f));
		iTemp = GC.getPromotionInfo(ePromotion).getDomainModifierPercent(iI);
		if (AI_getUnitAIType() == UNITAI_COUNTER)
		{
			iValue += (iTemp * 1);
		}
		else if ((AI_getUnitAIType() == UNITAI_ATTACK) ||
			       (AI_getUnitAIType() == UNITAI_RESERVE))
		{
			iValue += (iTemp / 2);
		}
		else
		{
			iValue += (iTemp / 8);
		}
	}

	if (iValue > 0)
	{
		iValue += GC.getGameINLINE().getSorenRandNum(15, "AI Promote");
	}

	return iValue;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_shadow(UnitAITypes eUnitAI, int iMax, int iMaxRatio, bool bWithCargoOnly)
{
	PROFILE_FUNC();

	CvUnit* pLoopUnit;
	CvUnit* pBestUnit;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	pBestUnit = NULL;

	for(pLoopUnit = GET_PLAYER(getOwnerINLINE()).firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = GET_PLAYER(getOwnerINLINE()).nextUnit(&iLoop))
	{
		if (pLoopUnit != this)
		{
			if (AI_plotValid(pLoopUnit->plot()))
			{
				if (pLoopUnit->isGroupHead())
				{
					if (!(pLoopUnit->isCargo()))
					{
						if (pLoopUnit->AI_getUnitAIType() == eUnitAI)
						{
							if (pLoopUnit->getGroup()->baseMoves() <= getGroup()->baseMoves())
							{
								if (!bWithCargoOnly || pLoopUnit->getGroup()->hasCargo())
								{
									int iShadowerCount = GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(pLoopUnit, MISSIONAI_SHADOW, getGroup());
									if (((-1 == iMax) || (iShadowerCount < iMax)) &&
										 ((-1 == iMaxRatio) || (iShadowerCount == 0) || (((100 * iShadowerCount) / std::max(1, pLoopUnit->getGroup()->countNumUnitAIType(eUnitAI))) <= iMaxRatio)))
									{
										if (!(pLoopUnit->plot()->isVisibleEnemyUnit(this)))
										{
											if (generatePath(pLoopUnit->plot(), 0, true, &iPathTurns))
											{
												//if (iPathTurns <= iMaxPath) XXX
												{
													iValue = 1 + pLoopUnit->getGroup()->getCargo();
													iValue *= 1000;
													iValue /= 1 + iPathTurns;

													if (iValue > iBestValue)
													{
														iBestValue = iValue;
														pBestUnit = pLoopUnit;
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_SHADOW, NULL, pBestUnit);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO_UNIT, pBestUnit->getOwnerINLINE(), pBestUnit->getID(), 0, false, false, MISSIONAI_SHADOW, NULL, pBestUnit);
			return true;
		}
	}

	return false;
}


// Returns true if a group was joined or a mission was pushed...
bool CvUnitAI::AI_group(UnitAITypes eUnitAI, int iMaxGroup, int iMaxOwnUnitAI, int iMinUnitAI, bool bIgnoreFaster, bool bIgnoreOwnUnitType, bool bStackOfDoom, int iMaxPath, bool bAllowRegrouping)
{
	PROFILE_FUNC();

	CvUnit* pLoopUnit;
	CvUnit* pBestUnit;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	// if we are on a transport, then do not regroup
	if (isCargo())
	{
		return false;
	}

	if (!bAllowRegrouping)
	{
		if (getGroup()->getNumUnits() > 1)
		{
			return false;
		}
	}
	
	if ((getDomainType() == DOMAIN_LAND) && !canMoveAllTerrain())
	{
		if (area()->getNumAIUnits(getOwnerINLINE(), eUnitAI) == 0)
		{
			return false;
		}
	}

	if (!AI_canGroupWithAIType(eUnitAI))
	{
		return false;
	}

	iBestValue = MAX_INT;
	pBestUnit = NULL;

	for(pLoopUnit = GET_PLAYER(getOwnerINLINE()).firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = GET_PLAYER(getOwnerINLINE()).nextUnit(&iLoop))
	{
		CvSelectionGroup* pLoopGroup = pLoopUnit->getGroup();
		CvPlot* pPlot = pLoopUnit->plot();
		if (AI_plotValid(pPlot))
		{
			if (iMaxPath > 0 || pPlot == plot())
			{
				if (!isEnemy(pPlot->getTeam()))
				{
					if (AI_allowGroup(pLoopUnit, eUnitAI))
					{
						if ((iMaxGroup == -1) || ((pLoopGroup->getNumUnits() + GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(pLoopUnit, MISSIONAI_GROUP, getGroup())) <= (iMaxGroup + ((bStackOfDoom) ? AI_stackOfDoomExtra() : 0))))
						{
							if ((iMaxOwnUnitAI == -1) || (pLoopGroup->countNumUnitAIType(AI_getUnitAIType()) <= (iMaxOwnUnitAI + ((bStackOfDoom) ? AI_stackOfDoomExtra() : 0))))
							{
								if ((iMinUnitAI == -1) || (pLoopGroup->countNumUnitAIType(eUnitAI) >= iMinUnitAI))
								{
									if (!bIgnoreFaster || (pLoopUnit->getGroup()->baseMoves() <= baseMoves()))
									{
										if (!bIgnoreOwnUnitType || (pLoopUnit->getUnitType() != getUnitType()))
										{
											if (!(pPlot->isVisibleEnemyUnit(this)))
											{
												if (generatePath(pPlot, 0, true, &iPathTurns))
												{
													if (iPathTurns <= iMaxPath)
													{
														iValue = 1000 * (iPathTurns + 1);
														iValue *= 4 + pLoopGroup->getCargo();
														iValue /= pLoopGroup->getNumUnits();


														if (iValue < iBestValue)
														{
															iBestValue = iValue;
															pBestUnit = pLoopUnit;
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			joinGroup(pBestUnit->getGroup());
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO_UNIT, pBestUnit->getOwnerINLINE(), pBestUnit->getID(), 0, false, false, MISSIONAI_GROUP, NULL, pBestUnit);
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_groupMergeRange(UnitAITypes eUnitAI, int iMaxRange, bool bBiggerOnly, bool bAllowRegrouping, bool bIgnoreFaster)
{
	PROFILE_FUNC();


 	// if we are on a transport, then do not regroup
	if (isCargo())
	{
		return false;
	}

   if (!bAllowRegrouping)
	{
		if (getGroup()->getNumUnits() > 1)
		{
			return false;
		}
	}
	
	if ((getDomainType() == DOMAIN_LAND) && !canMoveAllTerrain())
	{
		if (area()->getNumAIUnits(getOwnerINLINE(), eUnitAI) == 0)
		{
			return false;
		}
	}
	
	if (!AI_canGroupWithAIType(eUnitAI))
	{
		return false;
	}
	
	// cached values
	CvPlot* pPlot = plot();
	CvSelectionGroup* pGroup = getGroup();
	
	// best match
	CvUnit* pBestUnit = NULL;
	int iBestValue = MAX_INT;
	// iterate over plots at each range
	for (int iDX = -(iMaxRange); iDX <= iMaxRange; iDX++)
	{
		for (int iDY = -(iMaxRange); iDY <= iMaxRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pPlot->getX_INLINE(), pPlot->getY_INLINE(), iDX, iDY);
			
			if (pLoopPlot != NULL && pLoopPlot->getArea() == pPlot->getArea())
			{
				CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
				while (pUnitNode != NULL)
				{
					CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
					pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
					
					CvSelectionGroup* pLoopGroup = pLoopUnit->getGroup();

					if (AI_allowGroup(pLoopUnit, eUnitAI))
					{
						if (!bIgnoreFaster || (pLoopUnit->getGroup()->baseMoves() <= baseMoves()))
						{
							if (!bBiggerOnly || (pLoopGroup->getNumUnits() >= pGroup->getNumUnits()))
							{
								int iPathTurns;
								if (generatePath(pLoopPlot, 0, true, &iPathTurns))
								{
									if (iPathTurns <= (iMaxRange + 2))
									{
										int iValue = 1000 * (iPathTurns + 1);
										iValue /= pLoopGroup->getNumUnits();

										if (iValue < iBestValue)
										{
											iBestValue = iValue;
											pBestUnit = pLoopUnit;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			pGroup->mergeIntoGroup(pBestUnit->getGroup()); 
			return true;
		}
		else
		{
			pGroup->pushMission(MISSION_MOVE_TO_UNIT, pBestUnit->getOwnerINLINE(), pBestUnit->getID(), 0, false, false, MISSIONAI_GROUP, NULL, pBestUnit);
			return true;
		}
	}

	return false;
}

// Returns true if we loaded onto a transport or a mission was pushed...
bool CvUnitAI::AI_load(UnitAITypes eUnitAI, MissionAITypes eMissionAI, UnitAITypes eTransportedUnitAI, int iMinCargo, int iMinCargoSpace, int iMaxCargoSpace, int iMaxCargoOurUnitAI, int iFlags, int iMaxPath)
{
	PROFILE_FUNC();

	CvUnit* pLoopUnit;
	CvUnit* pBestUnit;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	// XXX what to do about groups???
	/*if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}*/

	if (getCargo() > 0)
	{
		return false;
	}

	if (isCargo())
	{
		getGroup()->pushMission(MISSION_SKIP);
		return true;
	}
	
	if ((getDomainType() == DOMAIN_LAND) && !canMoveAllTerrain())
	{
		if (area()->getNumAIUnits(getOwnerINLINE(), eUnitAI) == 0)
		{
			return false;
		}
	}

	// do not load transports if we are already in a land war
	AreaAITypes eAreaAIType = area()->getAreaAIType(getTeam());
	bool bLandWar = ((eAreaAIType == AREAAI_OFFENSIVE) || (eAreaAIType == AREAAI_DEFENSIVE) || (eAreaAIType == AREAAI_MASSING));
	if (!isBarbarian() && bLandWar && (eMissionAI != MISSIONAI_LOAD_SETTLER))
	{
		return false;
	}

	iBestValue = MAX_INT;
	pBestUnit = NULL;
	
	const int iLoadMissionAICount = 4;
	MissionAITypes aeLoadMissionAI[iLoadMissionAICount] = {MISSIONAI_LOAD_ASSAULT, MISSIONAI_LOAD_SETTLER, MISSIONAI_LOAD_SPECIAL, MISSIONAI_ATTACK_SPY};

	int iCurrentGroupSize = getGroup()->getNumUnits();

	for(pLoopUnit = GET_PLAYER(getOwnerINLINE()).firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = GET_PLAYER(getOwnerINLINE()).nextUnit(&iLoop))
	{
		if (pLoopUnit != this)
		{
			if (AI_plotValid(pLoopUnit->plot()))
			{
				if (canLoadUnit(pLoopUnit, pLoopUnit->plot()))
				{
					// special case ASSAULT_SEA UnitAI, so that, if a unit is marked escort, but can load units, it will load them
					// transport units might have been built as escort, this most commonly happens with galleons
					UnitAITypes eLoopUnitAI = pLoopUnit->AI_getUnitAIType();
					if (eLoopUnitAI == eUnitAI)// || (eUnitAI == UNITAI_ASSAULT_SEA && eLoopUnitAI == UNITAI_ESCORT_SEA))
					{
						int iCargoSpaceAvailable = pLoopUnit->cargoSpaceAvailable(getSpecialUnitType(), getDomainType());
						iCargoSpaceAvailable -= GET_PLAYER(getOwnerINLINE()).AI_unitTargetMissionAIs(pLoopUnit, aeLoadMissionAI, iLoadMissionAICount, getGroup());
						if (iCargoSpaceAvailable > 0)
						{
							if ((eTransportedUnitAI == NO_UNITAI) || (pLoopUnit->getUnitAICargo(eTransportedUnitAI) > 0))
							{
								if ((iMinCargo == -1) || (pLoopUnit->getCargo() >= iMinCargo))
								{
									if ((iMinCargoSpace == -1) || (pLoopUnit->cargoSpaceAvailable() >= iMinCargoSpace))
									{
										if ((iMaxCargoSpace == -1) || (pLoopUnit->cargoSpaceAvailable() <= iMaxCargoSpace))
										{
											if ((iMaxCargoOurUnitAI == -1) || (pLoopUnit->getUnitAICargo(AI_getUnitAIType()) <= iMaxCargoOurUnitAI))
											{
												if (getGroup()->getHeadUnitAI() != UNITAI_CITY_DEFENSE || !plot()->isCity() || (plot()->getTeam() != getTeam()))
												{
													if (!(pLoopUnit->plot()->isVisibleEnemyUnit(this)))
													{
														CvPlot* pUnitTargetPlot = pLoopUnit->getGroup()->AI_getMissionAIPlot();
														if ((pUnitTargetPlot == NULL) || (pUnitTargetPlot->getTeam() == getTeam()) || (!pUnitTargetPlot->isOwned() || !isPotentialEnemy(pUnitTargetPlot->getTeam(), pUnitTargetPlot)))
														{
															if (generatePath(pLoopUnit->plot(), iFlags, true, &iPathTurns))
															{
																if (iPathTurns <= iMaxPath)
																{
																	// prefer a transport that can hold as much of our group as possible 
																	iValue = (std::max(0, iCurrentGroupSize - iCargoSpaceAvailable) * 5) + iPathTurns;

																	if (iValue < iBestValue)
																	{
																		iBestValue = iValue;
																		pBestUnit = pLoopUnit;
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			getGroup()->setTransportUnit(pBestUnit); // XXX is this dangerous (not pushing a mission...) XXX air units?
			return true;
		}
		else
		{
			int iCargoSpaceAvailable = pBestUnit->cargoSpaceAvailable(getSpecialUnitType(), getDomainType());
			FAssertMsg(iCargoSpaceAvailable > 0, "best unit has no space");

			// split our group to fit on the transport
			CvSelectionGroup* pOtherGroup = NULL;
			CvSelectionGroup* pSplitGroup = getGroup()->splitGroup(iCargoSpaceAvailable, this, &pOtherGroup);			
			FAssertMsg(pSplitGroup != NULL, "splitGroup failed");
			FAssertMsg(m_iGroupID == pSplitGroup->getID(), "splitGroup failed to put unit in the new group");

			if (pSplitGroup != NULL)
			{
				CvPlot* pOldPlot = pSplitGroup->plot();
				pSplitGroup->pushMission(MISSION_MOVE_TO_UNIT, pBestUnit->getOwnerINLINE(), pBestUnit->getID(), iFlags, false, false, eMissionAI, NULL, pBestUnit);
				bool bMoved = (pSplitGroup->plot() != pOldPlot);
				if (!bMoved && pOtherGroup != NULL)
				{
					joinGroup(pOtherGroup);
				}
				return bMoved;
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardCityBestDefender()
{
	CvCity* pCity;
	CvPlot* pPlot;

	pPlot = plot();
	pCity = pPlot->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getOwnerINLINE() == getOwnerINLINE())
		{
			if (pPlot->getBestDefender(getOwnerINLINE()) == this)
			{
				getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				return true;
			}
		}
	}

	return false;
}

bool CvUnitAI::AI_guardCityMinDefender(bool bSearch)
{
	PROFILE_FUNC();
	
	CvCity* pPlotCity = plot()->getPlotCity();
	if ((pPlotCity != NULL) && (pPlotCity->getOwnerINLINE() == getOwnerINLINE()))
	{
		int iCityDefenderCount = pPlotCity->plot()->plotCount(PUF_isUnitAIType, UNITAI_CITY_DEFENSE, -1, getOwnerINLINE());
		if ((iCityDefenderCount - 1) < pPlotCity->AI_minDefenders())
		{
			if ((iCityDefenderCount <= 2) || (GC.getGame().getSorenRandNum(5, "AI shuffle defender") != 0))
			{
				getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				return true;
			}
		}
	}
	
	if (bSearch)
	{
		int iBestValue = 0;
		CvPlot* pBestPlot = NULL;
		CvPlot* pBestGuardPlot = NULL;
		
		CvCity* pLoopCity;
		int iLoop;

		int iCurrentTurn = GC.getGame().getGameTurn();
		for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
		{
			if (AI_plotValid(pLoopCity->plot()))
			{
				int iDefendersHave = pLoopCity->plot()->plotCount(PUF_isUnitAIType, UNITAI_CITY_DEFENSE, -1, getOwnerINLINE());
				int iDefendersNeed = pLoopCity->AI_minDefenders();
				if (iDefendersHave < iDefendersNeed)
				{
					if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
					{
						iDefendersHave += GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_GUARD_CITY, getGroup());
						if (iDefendersHave < iDefendersNeed + 1)
						{
							int iPathTurns;
							if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
							{
								if (iPathTurns <= 10)
								{
									int iValue = (iDefendersNeed - iDefendersHave) * 20;
									iValue += 2 * std::min(15, iCurrentTurn - pLoopCity->getGameTurnAcquired());
									if (pLoopCity->isOccupation())
									{
										iValue += 5;
									}
									iValue -= iPathTurns;

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestGuardPlot = pLoopCity->plot();
									}
								}
							}
						}
					}
				}
			}
		}
		if (pBestPlot != NULL)
		{
			if (atPlot(pBestGuardPlot))
			{
				FAssert(pBestGuardPlot == pBestPlot);
				// BTS: MISSION_SKIP, PAE: MISSION_FORTIFY
				//getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL); // BTS
				getGroup()->pushMission((canFortify(plot()) ? MISSION_FORTIFY : MISSION_SKIP), -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				return true;
			}
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pBestGuardPlot);
			return true;
		}
	}
	
	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardCity(bool bLeave, bool bSearch, int iMaxPath)
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pUnitNode;
	CvCity* pCity;
	CvCity* pLoopCity;
	CvUnit* pLoopUnit;
	CvPlot* pPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestGuardPlot;
	bool bDefend;
	int iExtra;
	int iCount;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	//FAssert(getDomainType() == DOMAIN_LAND);

	pPlot = plot();
	pCity = pPlot->getPlotCity();

	if ((pCity != NULL) && (pCity->getOwnerINLINE() == getOwnerINLINE())) // XXX check for other team?
	{
		if (bLeave && !(pCity->AI_isDanger()))
		{
			iExtra = 1;
		}
		else
		{
			iExtra = (bSearch ? 0 : -GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(pPlot, 2));
		}

		bDefend = false;

		if (pPlot->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE()) == 1) // XXX check for other team's units?
		{
			bDefend = true;
		}
		else if (!(pCity->AI_isDefended(((AI_isCityAIType()) ? -1 : 0) + iExtra))) // XXX check for other team's units?
		{
			if (AI_isCityAIType())
			{
				bDefend = true;
			}
			else
			{
				iCount = 0;

				pUnitNode = pPlot->headUnitNode();

				while (pUnitNode != NULL)
				{
					pLoopUnit = ::getUnit(pUnitNode->m_data);
					pUnitNode = pPlot->nextUnitNode(pUnitNode);

					if (pLoopUnit->getOwnerINLINE() == getOwnerINLINE())
					{
						if (pLoopUnit->isGroupHead())
						{
							if (!(pLoopUnit->isCargo()))
							{
								if (pLoopUnit->canDefend())
								{
									if (!(pLoopUnit->AI_isCityAIType()))
									{
										if (!(pLoopUnit->isHurt()))
										{
											if (pLoopUnit->isWaiting())
											{
												FAssert(pLoopUnit != this);
												iCount++;
											}
										}
									}
									else
									{
										if (pLoopUnit->getGroup()->getMissionType(0) != MISSION_SKIP)
										{
											iCount++;
										}
									}
								}
							}
						}
					}
				}

				if (!(pCity->AI_isDefended(iCount + iExtra))) // XXX check for other team's units?
				{
					bDefend = true;
				}
			}
		}

		if (bDefend)
		{			
			CvSelectionGroup* pOldGroup = getGroup();
			CvUnit* pEjectedUnit = getGroup()->AI_ejectBestDefender(pPlot);
			
			if (pEjectedUnit != NULL)
			{
				if (pPlot->plotCount(PUF_isCityAIType, -1, -1, getOwnerINLINE()) == 0)
				{
					if (pEjectedUnit->cityDefenseModifier() > 0)
					{
						pEjectedUnit->AI_setUnitAIType(UNITAI_CITY_DEFENSE);
					}
				}
				// BTS: MISSION_SKIP, PAE: MISSION_FORTIFY
				//pEjectedUnit->getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL); // BTS
				pEjectedUnit->getGroup()->pushMission((pEjectedUnit->canFortify(pEjectedUnit->plot()) ? MISSION_FORTIFY : MISSION_SKIP), -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				if (pEjectedUnit->getGroup() == pOldGroup || pEjectedUnit == this)
				{
					return true;
				}
				else
				{
					return false;
				}
			}
			else
			{
				//This unit is not suited for defense, skip the mission
				//to protect this city but encourage others to defend instead.
				getGroup()->pushMission(MISSION_SKIP);
				if (!isHurt())
				{
					finishMoves();
				}
			}
			return true;
		}
	}

	if (bSearch)
	{
		iBestValue = MAX_INT;
		pBestPlot = NULL;
		pBestGuardPlot = NULL;

		for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
		{
			if (AI_plotValid(pLoopCity->plot()))
			{
				if (!(pLoopCity->AI_isDefended((!AI_isCityAIType()) ? pLoopCity->plot()->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE(), NO_TEAM, PUF_isNotCityAIType) : 0)))	// XXX check for other team's units?
				{
					if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
					{
						if ((GC.getGame().getGameTurn() - pLoopCity->getGameTurnAcquired() < 10) || GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_GUARD_CITY, getGroup()) < 2)
						{
							if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
							{
								if (iPathTurns <= iMaxPath)
								{
									iValue = iPathTurns;

									if (iValue < iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestGuardPlot = pLoopCity->plot();
										FAssert(!atPlot(pBestPlot));
									}
								}
							}
						}
					}
				}

				if (pBestPlot != NULL)
				{
					break;
				}
			}
		}

		if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))
		{
			FAssert(!atPlot(pBestPlot));
			// split up group if we are going to defend, so rest of group has opportunity to do something else
			// this is deactivated, why?
//			if (getGroup()->getNumUnits() > 1)
//			{
//				getGroup()->AI_separate();	// will change group
//			}
//
//			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pBestGuardPlot);
//			return true;

			CvSelectionGroup* pOldGroup = getGroup();
			CvUnit* pEjectedUnit = getGroup()->AI_ejectBestDefender(pPlot);
			
			if (pEjectedUnit != NULL)
			{
				pEjectedUnit->getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				if (pEjectedUnit->getGroup() == pOldGroup || pEjectedUnit == this)
				{
					return true;
				}
				else
				{
					return false;
				}
			}
			else
			{
				//This unit is not suited for defense, skip the mission
				//to protect this city but encourage others to defend instead.
				if (atPlot(pBestGuardPlot))
				{
					getGroup()->pushMission(MISSION_SKIP);
				}
				else
				{
					getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, NULL);
				}
				return true;
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardCityAirlift()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}

	pCity = plot()->getPlotCity();

	if (pCity == NULL)
	{
		return false;
	}

	if (pCity->getMaxAirlift() == 0)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (pLoopCity != pCity)
		{
			if (canAirliftAt(pCity->plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
			{
				if (!(pLoopCity->AI_isDefended((!AI_isCityAIType()) ? pLoopCity->plot()->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE(), NO_TEAM, PUF_isNotCityAIType) : 0)))	// XXX check for other team's units?
				{
					iValue = pLoopCity->getPopulation();

					if (pLoopCity->AI_isDanger())
					{
						iValue *= 2;
					}

					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = pLoopCity->plot();
						FAssert(pLoopCity != pCity);
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRLIFT, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardBonus(int iMinValue)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestGuardPlot;
	ImprovementTypes eImprovement;
	BonusTypes eNonObsoleteBonus;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestGuardPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
			{
				eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(getTeam());

				if (eNonObsoleteBonus != NO_BONUS)
				{
					eImprovement = pLoopPlot->getImprovementType();

					if ((eImprovement != NO_IMPROVEMENT) && GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus))
					{
						iValue = GET_PLAYER(getOwnerINLINE()).AI_bonusVal(eNonObsoleteBonus);

						iValue += std::max(0, 200 * GC.getBonusInfo(eNonObsoleteBonus).getAIObjective());

						if (pLoopPlot->getPlotGroupConnectedBonus(getOwnerINLINE(), eNonObsoleteBonus) == 1)
						{
							iValue *= 2;
						}

						if (iValue > iMinValue)
						{
							if (!(pLoopPlot->isVisibleEnemyUnit(this)))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_GUARD_BONUS, getGroup()) == 0)
								{
									if (generatePath(pLoopPlot, 0, true, &iPathTurns))
									{
										iValue *= 1000;

										iValue /= (iPathTurns + 1);

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = getPathEndTurnPlot();
											pBestGuardPlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))
	{
		if (atPlot(pBestGuardPlot))
		{
			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_BONUS, pBestGuardPlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_BONUS, pBestGuardPlot);
			return true;
		}
	}

	return false;
}

int CvUnitAI::AI_getPlotDefendersNeeded(CvPlot* pPlot, int iExtra)
{
	int iNeeded = iExtra;
	BonusTypes eNonObsoleteBonus = pPlot->getNonObsoleteBonusType(getTeam());
	if (eNonObsoleteBonus != NO_BONUS)
	{
		iNeeded += (GET_PLAYER(getOwnerINLINE()).AI_bonusVal(eNonObsoleteBonus) + 10) / 19;
	}

	int iDefense = pPlot->defenseModifier(getTeam(), true);

	iNeeded += (iDefense + 25) / 50;

	if (iNeeded == 0)
	{
		return 0;
	}

	iNeeded += GET_PLAYER(getOwnerINLINE()).AI_getPlotAirbaseValue(pPlot) / 50;

	int iNumHostiles = 0;
	int iNumPlots = 0;

	int iRange = 2;
	for (int iX = -iRange; iX <= iRange; iX++)
	{
		for (int iY = -iRange; iY <= iRange; iY++)
		{
			CvPlot* pLoopPlot = plotXY(pPlot->getX_INLINE(), pPlot->getY_INLINE(), iX, iY);
			if (pLoopPlot != NULL)
			{
				iNumHostiles += pLoopPlot->getNumVisibleEnemyDefenders(this);
				if ((pLoopPlot->getTeam() != getTeam()) || pLoopPlot->isCoastalLand())
				{
				    iNumPlots++;
                    if (isEnemy(pLoopPlot->getTeam()))
                    {
                        iNumPlots += 4;
                    }
				}
			}
		}
	}

	if ((iNumHostiles == 0) && (iNumPlots < 4))
	{
		if (iNeeded > 1)
		{
			iNeeded = 1;
		}
		else
		{
			iNeeded = 0;
		}
	}

	return iNeeded;
}

bool CvUnitAI::AI_guardFort(bool bSearch)
{
	PROFILE_FUNC();
	
	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		ImprovementTypes eImprovement = plot()->getImprovementType();
		// 7.21: Handelsposten im eigenen Stadtradius nicht bewachen, er wird ueberbaut
		if (eImprovement != NO_IMPROVEMENT && !(eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_HANDELSPOSTEN") && plot()->getWorkingCity() != NULL))
		{
			// 7.23 Turm auf einem Pass mit mind. 2 Verteidigern, nicht direkt neben der Stadt
			bool bPassTower = ((eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_TURM") || eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_TURM2")) && plot()->isPAEPass() && !plot()->isPAENextToCity(getOwnerINLINE()));
			if ((GC.getImprovementInfo(eImprovement).isActsAsCity() || bPassTower) && !plot()->isPAETowerToReplace(getOwnerINLINE())) // 7.23 nicht bewachen, was ersetzt wird
			{
				int iNeeded = AI_getPlotDefendersNeeded(plot(), 0);
				if (bPassTower)
				{
					iNeeded = std::max(2, iNeeded);
				}
				if (plot()->plotCount(PUF_isCityAIType, -1, -1, getOwnerINLINE()) <= iNeeded)
				{
					getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_BONUS, plot());
					return true;
				}
			}
		}
	}
	
	if (!bSearch)
	{
		return false;
	}

	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestGuardPlot = NULL;

	for (int iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot) && !atPlot(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
			{
				ImprovementTypes eImprovement = pLoopPlot->getImprovementType();
				// 7.21: Handelsposten im eigenen Stadtradius nicht bewachen
				if (eImprovement != NO_IMPROVEMENT && !(eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_HANDELSPOSTEN") && pLoopPlot->getWorkingCity() != NULL))
				{
					// 7.23 Turm auf einem Pass mit mind. 2 Verteidigern, nicht direkt neben der Stadt
					bool bPassTower = ((eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_TURM") || eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_TURM2")) && pLoopPlot->isPAEPass() && !pLoopPlot->isPAENextToCity(getOwnerINLINE()));
					if ((GC.getImprovementInfo(eImprovement).isActsAsCity() || bPassTower) && !pLoopPlot->isPAETowerToReplace(getOwnerINLINE())) // 7.23 nicht bewachen, was ersetzt wird
					{
						int iValue = AI_getPlotDefendersNeeded(pLoopPlot, 0);
						if (bPassTower)
						{
							iValue = std::max(2, iValue);
						}

						if (iValue > 0)
						{
							if (!(pLoopPlot->isVisibleEnemyUnit(this)))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_GUARD_BONUS, getGroup()) < iValue)
								{
									int iPathTurns;
									if (generatePath(pLoopPlot, 0, true, &iPathTurns))
									{
										iValue *= 1000;

										iValue /= (iPathTurns + 2);

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = getPathEndTurnPlot();
											pBestGuardPlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))
	{
		if (atPlot(pBestGuardPlot))
		{
			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_BONUS, pBestGuardPlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_BONUS, pBestGuardPlot);
			return true;
		}
	}

	return false;
}
// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardCitySite()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestGuardPlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestGuardPlot = NULL;

	for (iI = 0; iI < GET_PLAYER(getOwnerINLINE()).AI_getNumCitySites(); iI++)
	{
		pLoopPlot = GET_PLAYER(getOwnerINLINE()).AI_getCitySite(iI);
		if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_GUARD_CITY, getGroup()) == 0)
		{
			if (generatePath(pLoopPlot, 0, true, &iPathTurns))
			{
				iValue = pLoopPlot->getFoundValue(getOwnerINLINE());
				if (iValue > iBestValue)
				{
					iBestValue = iValue;
					pBestPlot = getPathEndTurnPlot();
					pBestGuardPlot = pLoopPlot;
				}
			}
		}
	}
	
	if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))
	{
		if (atPlot(pBestGuardPlot))
		{
			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, pBestGuardPlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pBestGuardPlot);
			return true;
		}
	}

	return false;
}



// Returns true if a mission was pushed...
bool CvUnitAI::AI_guardSpy(int iRandomPercent)
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestGuardPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestGuardPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
			{
				iValue = 0;
				if (pLoopCity->isProductionUnit())
				{
					if (isLimitedUnitClass((UnitClassTypes)(GC.getUnitInfo(pLoopCity->getProductionUnit()).getUnitClassType())))
					{
						iValue = 4;
					}
				}
				else if (pLoopCity->isProductionBuilding())
				{
					if (isLimitedWonderClass((BuildingClassTypes)(GC.getBuildingInfo(pLoopCity->getProductionBuilding()).getBuildingClassType())))
					{
						iValue = 5;
					}
				}
				else if (pLoopCity->isProductionProject())
				{
					if (isLimitedProject(pLoopCity->getProductionProject()))
					{
						iValue = 6;
					}
				}
				if (iValue > 0)
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_GUARD_SPY, getGroup()) == 0)
					{
						int iPathTurns;
						if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
						{
							iValue *= 100 + GC.getGameINLINE().getSorenRandNum(iRandomPercent, "AI Guard Spy");
							//iValue /= 100;
							iValue /= iPathTurns + 1;

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
								pBestGuardPlot = pLoopCity->plot();
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestGuardPlot != NULL))
	{
		if (atPlot(pBestGuardPlot))
		{
			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_SPY, pBestGuardPlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_SPY, pBestGuardPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_destroySpy()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvCity* pBestCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestCity = NULL;

	for (iI = 0; iI < MAX_CIV_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive())
		{
			if (GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_getAttitude((PlayerTypes)iI) <= ATTITUDE_ANNOYED)
				{
					for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
					{
						if (AI_plotValid(pLoopCity->plot()))
						{
							if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_ATTACK_SPY, getGroup()) == 0)
							{
								if (generatePath(pLoopCity->plot(), 0, true))
								{
									iValue = (pLoopCity->getPopulation() * 2);

									iValue += pLoopCity->getYieldRate(YIELD_PRODUCTION);

									if (atPlot(pLoopCity->plot()))
									{
										iValue *= 4;
										iValue /= 3;
									}

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestCity = pLoopCity;
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestCity != NULL))
	{
		if (atPlot(pBestCity->plot()))
		{
			if (canDestroy(pBestCity->plot()))
			{
				if (pBestCity->getProduction() > ((pBestCity->getProductionNeeded() * 2) / 3))
				{
					if (pBestCity->isProductionUnit())
					{
						if (isLimitedUnitClass((UnitClassTypes)(GC.getUnitInfo(pBestCity->getProductionUnit()).getUnitClassType())))
						{
							getGroup()->pushMission(MISSION_DESTROY);
							return true;
						}
					}
					else if (pBestCity->isProductionBuilding())
					{
						if (isLimitedWonderClass((BuildingClassTypes)(GC.getBuildingInfo(pBestCity->getProductionBuilding()).getBuildingClassType())))
						{
							getGroup()->pushMission(MISSION_DESTROY);
							return true;
						}
					}
					else if (pBestCity->isProductionProject())
					{
						if (isLimitedProject(pBestCity->getProductionProject()))
						{
							getGroup()->pushMission(MISSION_DESTROY);
							return true;
						}
					}
				}
			}

			getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_ATTACK_SPY, pBestCity->plot());
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_ATTACK_SPY, pBestCity->plot());
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_sabotageSpy()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestSabotagePlot;
	bool abPlayerAngry[MAX_PLAYERS];
	ImprovementTypes eImprovement;
	BonusTypes eNonObsoleteBonus;
	int iValue;
	int iBestValue;
	int iI;

	for (iI = 0; iI < MAX_PLAYERS; iI++)
	{
		abPlayerAngry[iI] = false;

		if (GET_PLAYER((PlayerTypes)iI).isAlive())
		{
			if (GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_getAttitude((PlayerTypes)iI) <= ATTITUDE_ANNOYED)
				{
					abPlayerAngry[iI] = true;
				}
			}
		}
	}

	iBestValue = 0;
	pBestPlot = NULL;
	pBestSabotagePlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->isOwned())
			{
				if (pLoopPlot->getTeam() != getTeam())
				{
					if (abPlayerAngry[pLoopPlot->getOwnerINLINE()])
					{
						eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(pLoopPlot->getTeam());

						if (eNonObsoleteBonus != NO_BONUS)
						{
							eImprovement = pLoopPlot->getImprovementType();

							if ((eImprovement != NO_IMPROVEMENT) && GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus))
							{
								if (canSabotage(pLoopPlot))
								{
									iValue = GET_PLAYER(pLoopPlot->getOwnerINLINE()).AI_bonusVal(eNonObsoleteBonus);

									if (pLoopPlot->isConnectedToCapital() && (pLoopPlot->getPlotGroupConnectedBonus(pLoopPlot->getOwnerINLINE(), eNonObsoleteBonus) == 1))
									{
										iValue *= 3;
									}

									if (iValue > 25)
									{
										if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_ATTACK_SPY, getGroup()) == 0)
										{
											if (generatePath(pLoopPlot, 0, true))
											{
												if (iValue > iBestValue)
												{
													iBestValue = iValue;
													pBestPlot = getPathEndTurnPlot();
													pBestSabotagePlot = pLoopPlot;
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestSabotagePlot != NULL))
	{
		if (atPlot(pBestSabotagePlot))
		{
			getGroup()->pushMission(MISSION_SABOTAGE);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_ATTACK_SPY, pBestSabotagePlot);
			return true;
		}
	}

	return false;
}


bool CvUnitAI::AI_pickupTargetSpy()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestPickupPlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	pCity = plot()->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getOwnerINLINE() == getOwnerINLINE())
		{
			if (pCity->isCoastal(GC.getMIN_WATER_SIZE_FOR_OCEAN()))
			{
				getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_ATTACK_SPY, pCity->plot());
				return true;
			}
		}
	}

	iBestValue = MAX_INT;
	pBestPlot = NULL;
	pBestPickupPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (pLoopCity->isCoastal(GC.getMIN_WATER_SIZE_FOR_OCEAN()))
			{
				if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
				{
					if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
					{
						iValue = iPathTurns;

						if (iValue < iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = getPathEndTurnPlot();
							pBestPickupPlot = pLoopCity->plot();
							FAssert(!atPlot(pBestPlot));
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestPickupPlot != NULL))
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_ATTACK_SPY, pBestPickupPlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_chokeDefend()
{
	CvCity* pCity;
	int iPlotDanger;

	FAssert(AI_isCityAIType());

	// XXX what about amphib invasions?

	pCity = plot()->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getOwnerINLINE() == getOwnerINLINE())
		{
			if (pCity->AI_neededDefenders() > 1)
			{
				if (pCity->AI_isDefended(pCity->plot()->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE(), NO_TEAM, PUF_isNotCityAIType)))
				{
					iPlotDanger = GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(plot(), 3);

					if (iPlotDanger <= 4)
					{
						if (AI_anyAttack(1, 65, std::max(0, (iPlotDanger - 1))))
						{
							return true;
						}
					}
				}
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_heal(int iDamagePercent, int iMaxPath)
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pEntityNode;
	std::vector<CvUnit*> aeDamagedUnits;
	CvSelectionGroup* pGroup;
	CvUnit* pLoopUnit;
	int iTotalDamage;
	int iTotalHitpoints;
	int iHurtUnitCount;
	bool bRetreat;
	
	if (plot()->getFeatureType() != NO_FEATURE)
	{
		if (GC.getFeatureInfo(plot()->getFeatureType()).getTurnDamage() != 0)
		{
			//Pass through
			//(actively seeking a safe spot may result in unit getting stuck)
			return false;
		}
	}
	
	pGroup = getGroup();
	
	if (iDamagePercent == 0)
	{
	    iDamagePercent = 10;	    
	}	

	bRetreat = false;
	
    if (getGroup()->getNumUnits() == 1)
	{
	    if (getDamage() > 0)
        {
        	
            if (plot()->isCity() || (healTurns(plot()) == 1))
            {
                if (!(isAlwaysHeal()))
                {
                    getGroup()->pushMission(MISSION_HEAL);
                    return true;
                }
            }
        }
        return false;
	}
	
	iMaxPath = std::min(iMaxPath, 2);

	pEntityNode = getGroup()->headUnitNode();

    iTotalDamage = 0;
    iTotalHitpoints = 0;
    iHurtUnitCount = 0;
	while (pEntityNode != NULL)
	{
		pLoopUnit = ::getUnit(pEntityNode->m_data);
		FAssert(pLoopUnit != NULL);
		pEntityNode = pGroup->nextUnitNode(pEntityNode);

		int iDamageThreshold = (pLoopUnit->maxHitPoints() * iDamagePercent) / 100;

		if (NO_UNIT != getLeaderUnitType())
		{
			iDamageThreshold /= 2;
		}
		
		if (pLoopUnit->getDamage() > 0)
		{
		    iHurtUnitCount++;
		}
		iTotalDamage += pLoopUnit->getDamage();
		iTotalHitpoints += pLoopUnit->maxHitPoints();
		

		if (pLoopUnit->getDamage() > iDamageThreshold)
		{
			bRetreat = true;

			if (!(pLoopUnit->hasMoved()))
			{
				if (!(pLoopUnit->isAlwaysHeal()))
				{
					if (pLoopUnit->healTurns(pLoopUnit->plot()) <= iMaxPath)
					{
					    aeDamagedUnits.push_back(pLoopUnit);
					}
				}
			}
		}
	}
	if (iHurtUnitCount == 0)
	{
	    return false;
	}
	
	bool bPushedMission = false;
    if (plot()->isCity() && (plot()->getOwnerINLINE() == getOwnerINLINE()))
	{
		FAssertMsg(((int) aeDamagedUnits.size()) <= iHurtUnitCount, "damaged units array is larger than our hurt unit count");

		for (unsigned int iI = 0; iI < aeDamagedUnits.size(); iI++)
		{
			CvUnit* pUnitToHeal = aeDamagedUnits[iI];
			pUnitToHeal->joinGroup(NULL);
			pUnitToHeal->getGroup()->pushMission(MISSION_HEAL);

			// note, removing the head unit from a group will force the group to be completely split if non-human
			if (pUnitToHeal == this)
			{
				bPushedMission = true;
			}

			iHurtUnitCount--;
		}
	}
	
	if ((iHurtUnitCount * 2) > pGroup->getNumUnits())
	{
		FAssertMsg(pGroup->getNumUnits() > 0, "group now has zero units");
	
	    if (AI_moveIntoCity(2))
		{
			return true;
		}
		else if (healRate(plot()) > 10)
	    {
            pGroup->pushMission(MISSION_HEAL);
            return true;
	    }
	}
	
	return bPushedMission;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_afterAttack()
{
	if (!isMadeAttack())
	{
		return false;
	}
	
	if (!canFight())
	{
		return false;
	}

	if (isBlitz())
	{
		return false;
	}

	if (getDomainType() == DOMAIN_LAND)
	{
		if (AI_guardCity(false, true, 1))
		{
			return true;
		}
	}

	if (AI_pillageRange(1))
	{
		return true;
	}

	if (AI_retreatToCity(false, false, 1))
	{
		return true;
	}

	if (AI_hide())
	{
		return true;
	}

	if (AI_goody(1))
	{
		return true;
	}

	if (AI_pillageRange(2))
	{
		return true;
	}

	if (AI_defend())
	{
		return true;
	}

	if (AI_safety())
	{
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_goldenAge()
{
	if (canGoldenAge(plot()))
	{
		if (PAE_AI_LOG_ON(1))
		{
			PAEAILogGreatReason(this, "Wert %d je Person gegen %d Forschung", GET_PLAYER(getOwnerINLINE()).AI_calculateGoldenAgeValue() / std::max(1, GET_PLAYER(getOwnerINLINE()).unitsRequiredForGoldenAge()), getDiscoverResearch(NO_TECH));
		}
		getGroup()->pushMission(MISSION_GOLDEN_AGE);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_spreadReligion()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestSpreadPlot;
	ReligionTypes eReligion;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iPlayerMultiplierPercent;
	int iLoop;
	int iI;


    bool bCultureVictory = GET_PLAYER(getOwnerINLINE()).AI_isDoVictoryStrategy(AI_VICTORY_CULTURE2);
	eReligion = NO_RELIGION;

	if (eReligion == NO_RELIGION)
	{
		if (GET_PLAYER(getOwnerINLINE()).getStateReligion() != NO_RELIGION)
		{
			if (m_pUnitInfo->getReligionSpreads(GET_PLAYER(getOwnerINLINE()).getStateReligion()) > 0)
			{
				eReligion = GET_PLAYER(getOwnerINLINE()).getStateReligion();
			}
		}
	}

	if (eReligion == NO_RELIGION)
	{
		for (iI = 0; iI < GC.getNumReligionInfos(); iI++)
		{
			//if (bCultureVictory || GET_TEAM(getTeam()).hasHolyCity((ReligionTypes)iI))
			{
				if (m_pUnitInfo->getReligionSpreads((ReligionTypes)iI) > 0)
				{
					eReligion = ((ReligionTypes)iI);
					break;
				}
			}
		}
	}

	if (eReligion == NO_RELIGION)
	{
		return false;
	}

	bool bHasHolyCity = GET_TEAM(getTeam()).hasHolyCity(eReligion);
	bool bHasAnyHolyCity = bHasHolyCity;
	if (!bHasAnyHolyCity)
	{
		for (iI = 0; !bHasAnyHolyCity && iI < GC.getNumReligionInfos(); iI++)
		{
			bHasAnyHolyCity = GET_TEAM(getTeam()).hasHolyCity((ReligionTypes)iI);
		}
	}

	iBestValue = 0;
	pBestPlot = NULL;
	pBestSpreadPlot = NULL;

	for (iI = 0; iI < MAX_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive())
		{
		    iPlayerMultiplierPercent = 0;

			if (GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
			{
				if (bHasHolyCity)
				{
					iPlayerMultiplierPercent = 100;
					if (!bCultureVictory || ((eReligion == GET_PLAYER(getOwnerINLINE()).getStateReligion()) && bHasHolyCity))
					{
						if (GET_PLAYER((PlayerTypes)iI).getStateReligion() == NO_RELIGION)
						{
							if (0 == (GET_PLAYER((PlayerTypes)iI).getNonStateReligionHappiness()))
							{
								iPlayerMultiplierPercent += 600;
							}
						}
						else if (GET_PLAYER((PlayerTypes)iI).getStateReligion() == eReligion)
						{
							iPlayerMultiplierPercent += 300;
						}
						else
						{
							if (GET_PLAYER((PlayerTypes)iI).hasHolyCity(GET_PLAYER((PlayerTypes)iI).getStateReligion()))
							{
								iPlayerMultiplierPercent += 50;
							}
							else
							{
								iPlayerMultiplierPercent += 300;
							}
						}
						
						int iReligionCount = GET_PLAYER((PlayerTypes)iI).countTotalHasReligion();
						int iCityCount = GET_PLAYER(getOwnerINLINE()).getNumCities();
						//magic formula to produce normalized adjustment factor based on religious infusion
						int iAdjustment = (100 * (iCityCount + 1));
						iAdjustment /= ((iCityCount + 1) + iReligionCount);
						iAdjustment = (((iAdjustment - 25) * 4) / 3);
						
						iAdjustment = (std::max(10, iAdjustment));
						
						iPlayerMultiplierPercent *= iAdjustment;
						iPlayerMultiplierPercent /= 100;

						// if we have a holy city, but not this holy city, then we will likely switch
						// religions soon, so try to spread this religion internally, not externally
						if (bHasAnyHolyCity && !bHasHolyCity)
						{
							iPlayerMultiplierPercent /= 10;
						}
					}
				}
			}
			else if (iI == getOwnerINLINE())
			{
				iPlayerMultiplierPercent = 100;
			}
			else if (bHasHolyCity)
			{
				iPlayerMultiplierPercent = 80;
			}
			
			if (iPlayerMultiplierPercent > 0)
			{
				for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
				{

					if (AI_plotValid(pLoopCity->plot()) && pLoopCity->area() == area())
					{
						if (canSpread(pLoopCity->plot(), eReligion))
						{
							if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_SPREAD, getGroup()) == 0)
								{
									if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
									{
										iValue = (7 + (pLoopCity->getPopulation() * 4));

										bool bOurCity = false;
										if (pLoopCity->getOwnerINLINE() == getOwnerINLINE())
										{
											iValue *= (bCultureVictory ? 16 : 4);
											bOurCity = true;
										}
										else if (pLoopCity->getTeam() == getTeam())
										{
											iValue *= 3;
											bOurCity = true;
										}
										else
										{
											iValue *= iPlayerMultiplierPercent;
											iValue /= 100;
										}
										
										int iCityReligionCount = pLoopCity->getReligionCount();
										int iReligionCountFactor = iCityReligionCount;

										if (bOurCity)
										{
											// count cities with no religion the same as cities with 2 religions
											// prefer a city with exactly 1 religion already
											if (iCityReligionCount == 0)
											{
												iReligionCountFactor = 2;
											}
											else if (iCityReligionCount == 1)
											{
												iValue *= 2;
											}
										}
										else
										{
											// absolutely prefer cities with zero religions
											if (iCityReligionCount == 0)
											{
												iValue *= 2;
											}

											// not our city, so prefer the lowest number of religions (increment so no divide by zero)
											iReligionCountFactor++;
										}

										iValue /= iReligionCountFactor;

										FAssert(iPathTurns > 0);
										
										bool bForceMove = false;
										if (isHuman())
										{
											//If human, prefer to spread to the player where automated from.
											if (plot()->getOwnerINLINE() == pLoopCity->getOwnerINLINE())
											{
												iValue *= 10;
												if (pLoopCity->isRevealed(getTeam(), false))
												{
													bForceMove = true;
												}
											}
										}

										iValue *= 1000;

										iValue /= (iPathTurns + 2);

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = bForceMove ? pLoopCity->plot() : getPathEndTurnPlot();
											pBestSpreadPlot = pLoopCity->plot();
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestSpreadPlot != NULL))
	{
		if (atPlot(pBestSpreadPlot))
		{
			getGroup()->pushMission(MISSION_SPREAD, eReligion);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_SPREAD, pBestSpreadPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_spreadCorporation()
{
	PROFILE_FUNC();

	CorporationTypes eCorporation = NO_CORPORATION;	

	for (int iI = 0; iI < GC.getNumCorporationInfos(); ++iI)
	{
		if (m_pUnitInfo->getCorporationSpreads((CorporationTypes)iI) > 0)
		{
			eCorporation = ((CorporationTypes)iI);
			break;
		}
	}

	if (NO_CORPORATION == eCorporation)
	{
		return false;
	}
	// PAE
	bool bHasHQ = (GET_TEAM(getTeam()).hasHeadquarters(eCorporation));

	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestSpreadPlot = NULL;

	CvTeam& kTeam = GET_TEAM(getTeam());
	for (int iI = 0; iI < MAX_PLAYERS; iI++)
	{
		CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iI);
		if (kLoopPlayer.isAlive() && (bHasHQ || (getTeam() == kLoopPlayer.getTeam())))
		{
			int iLoopPlayerCorpCount = kLoopPlayer.countCorporations(eCorporation);
			CvTeam& kLoopTeam = GET_TEAM(kLoopPlayer.getTeam());
			int iLoop;
			for (CvCity* pLoopCity = kLoopPlayer.firstCity(&iLoop); NULL != pLoopCity; pLoopCity = kLoopPlayer.nextCity(&iLoop))
			{
				if (AI_plotValid(pLoopCity->plot()))
				{
					if (canSpreadCorporation(pLoopCity->plot(), eCorporation))
					{
						if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
						{
							if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_SPREAD_CORPORATION, getGroup()) == 0)
							{
								int iPathTurns;
								if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
								{
									int iValue = (10 + pLoopCity->getPopulation() * 2);

									if (pLoopCity->getOwnerINLINE() == getOwnerINLINE())
									{
										iValue *= 4;
									}
									else if (kLoopTeam.isVassal(getTeam()))
									{
										iValue *= 3;
									}
									else if (kTeam.isVassal(kLoopTeam.getID()))
									{
										if (iLoopPlayerCorpCount == 0)
										{
											iValue *= 10;
										}
										else
										{
											iValue *= 3;
											iValue /= 2;
										}
									}
									else if (pLoopCity->getTeam() == getTeam())
									{
										iValue *= 2;
									}

									if (iLoopPlayerCorpCount == 0)
									{
										//Generally prefer to heavily target one player
										iValue /= 2;
									}

									bool bForceMove = false;
									if (isHuman())
									{
										//If human, prefer to spread to the player where automated from.
										if (plot()->getOwnerINLINE() == pLoopCity->getOwnerINLINE())
										{
											iValue *= 10;
											if (pLoopCity->isRevealed(getTeam(), false))
											{
												bForceMove = true;
											}
										}
									}

									FAssert(iPathTurns > 0);

									iValue *= 1000;

									iValue /= (iPathTurns + 1);

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = bForceMove ? pLoopCity->plot() : getPathEndTurnPlot();
										pBestSpreadPlot = pLoopCity->plot();
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestSpreadPlot != NULL))
	{
		if (atPlot(pBestSpreadPlot))
		{
			if (canSpreadCorporation(pBestSpreadPlot, eCorporation))
			{
				getGroup()->pushMission(MISSION_SPREAD_CORPORATION, eCorporation);
			}
			else
			{
				getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_SPREAD_CORPORATION, pBestSpreadPlot);
			}
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_SPREAD_CORPORATION, pBestSpreadPlot);
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_spreadReligionAirlift()
{
	PROFILE_FUNC();

	CvPlot* pBestPlot;
	ReligionTypes eReligion;
	int iValue;
	int iBestValue;
	int iI;

	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}

	CvCity* pCity = plot()->getPlotCity();

	if (pCity == NULL)
	{
		return false;
	}

	if (pCity->getMaxAirlift() == 0)
	{
		return false;
	}

	//bool bCultureVictory = GET_PLAYER(getOwnerINLINE()).AI_isDoVictoryStrategy(AI_VICTORY_CULTURE2);
	eReligion = NO_RELIGION;

	if (eReligion == NO_RELIGION)
	{
		if (GET_PLAYER(getOwnerINLINE()).getStateReligion() != NO_RELIGION)
		{
			if (m_pUnitInfo->getReligionSpreads(GET_PLAYER(getOwnerINLINE()).getStateReligion()) > 0)
			{
				eReligion = GET_PLAYER(getOwnerINLINE()).getStateReligion();
			}
		}
	}

	if (eReligion == NO_RELIGION)
	{
		for (iI = 0; iI < GC.getNumReligionInfos(); iI++)
		{
			//if (bCultureVictory || GET_TEAM(getTeam()).hasHolyCity((ReligionTypes)iI))
			{
				if (m_pUnitInfo->getReligionSpreads((ReligionTypes)iI) > 0)
				{
					eReligion = ((ReligionTypes)iI);
					break;
				}
			}
		}
	}

	if (eReligion == NO_RELIGION)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (int iI = 0; iI < MAX_PLAYERS; iI++)
	{
		CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iI);
		if (kLoopPlayer.isAlive() && (getTeam() == kLoopPlayer.getTeam()))
		{
			int iLoop;
			for (CvCity* pLoopCity = kLoopPlayer.firstCity(&iLoop); NULL != pLoopCity; pLoopCity = kLoopPlayer.nextCity(&iLoop))
			{
				if (canAirliftAt(pCity->plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
				{
					if (canSpread(pLoopCity->plot(), eReligion))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_SPREAD, getGroup()) == 0)
						{
							iValue = (7 + (pLoopCity->getPopulation() * 4));
							
							int iCityReligionCount = pLoopCity->getReligionCount();
							int iReligionCountFactor = iCityReligionCount;

							// count cities with no religion the same as cities with 2 religions
							// prefer a city with exactly 1 religion already
							if (iCityReligionCount == 0)
							{
								iReligionCountFactor = 2;
							}
							else if (iCityReligionCount == 1)
							{
								iValue *= 2;
							}
							
							iValue /= iReligionCountFactor;
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopCity->plot();
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRLIFT, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_SPREAD, pBestPlot);
		return true;
	}

	return false;	
}

bool CvUnitAI::AI_spreadCorporationAirlift()
{
	PROFILE_FUNC();
	
	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}

	CvCity* pCity = plot()->getPlotCity();

	if (pCity == NULL)
	{
		return false;
	}

	if (pCity->getMaxAirlift() == 0)
	{
		return false;
	}
	
	CorporationTypes eCorporation = NO_CORPORATION;	

	for (int iI = 0; iI < GC.getNumCorporationInfos(); ++iI)
	{
		if (m_pUnitInfo->getCorporationSpreads((CorporationTypes)iI) > 0)
		{
			eCorporation = ((CorporationTypes)iI);
			break;
		}
	}

	if (NO_CORPORATION == eCorporation)
	{
		return false;
	}

	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;

	for (int iI = 0; iI < MAX_PLAYERS; iI++)
	{
		CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iI);
		if (kLoopPlayer.isAlive() && (getTeam() == kLoopPlayer.getTeam()))
		{
			int iLoop;
			for (CvCity* pLoopCity = kLoopPlayer.firstCity(&iLoop); NULL != pLoopCity; pLoopCity = kLoopPlayer.nextCity(&iLoop))
			{
				if (canAirliftAt(pCity->plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
				{
					if (canSpreadCorporation(pLoopCity->plot(), eCorporation))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_SPREAD_CORPORATION, getGroup()) == 0)
						{
							int iValue = (pLoopCity->getPopulation() * 4);

							if (pLoopCity->getOwnerINLINE() == getOwnerINLINE())
							{
								iValue *= 4;
							}
							else
							{
								iValue *= 3;
							}
							
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopCity->plot();
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRLIFT, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_SPREAD, pBestPlot);
		return true;
	}

	return false;	
}
	
// Returns true if a mission was pushed...
bool CvUnitAI::AI_discover(bool bThisTurnOnly, bool bFirstResearchOnly)
{
	TechTypes eDiscoverTech;
	bool bIsFirstTech;
	int iPercentWasted = 0;

	if (canDiscover(plot()))
	{
		eDiscoverTech = getDiscoveryTech();
		bIsFirstTech = (GET_PLAYER(getOwnerINLINE()).AI_isFirstTech(eDiscoverTech));

        if (bFirstResearchOnly && !bIsFirstTech)
        {
            return false;
        }

		iPercentWasted = (100 - ((getDiscoverResearch(eDiscoverTech) * 100) / getDiscoverResearch(NO_TECH)));
		FAssert(((iPercentWasted >= 0) && (iPercentWasted <= 100)));


        if (getDiscoverResearch(eDiscoverTech) >= GET_TEAM(getTeam()).getResearchLeft(eDiscoverTech))
        {
            if ((iPercentWasted < 51) && bFirstResearchOnly && bIsFirstTech)
            {
				PAEAILogGreatReason(this, "als Erster entdeckt und sofort fertig, %d Prozent verschenkt", iPercentWasted);
                getGroup()->pushMission(MISSION_DISCOVER);
                return true;
            }

            if (iPercentWasted < (bIsFirstTech ? 31 : 11))
            {
                //I need a good way to assess if the tech is actually valuable...
                //but don't have one.
				PAEAILogGreatReason(this, "sofort fertig%s, %d Prozent verschenkt", bIsFirstTech ? " und als Erster" : "", iPercentWasted);
                getGroup()->pushMission(MISSION_DISCOVER);
                return true;
            }
        }
        else if (bThisTurnOnly)
        {
            return false;
        }

        if (iPercentWasted <= 11)
        {
            if (GET_PLAYER(getOwnerINLINE()).getCurrentResearch() == eDiscoverTech)
            {
				PAEAILogGreatReason(this, "treibt aktuelle Forschung voran, %d Prozent verschenkt", iPercentWasted);
                getGroup()->pushMission(MISSION_DISCOVER);
                return true;
            }
        }
    }
	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_lead(std::vector<UnitAITypes>& aeUnitAITypes)
{
	PROFILE_FUNC();

	FAssertMsg(!isHuman(), "isHuman did not return false as expected");
	FAssertMsg(AI_getUnitAIType() != NO_UNITAI, "AI_getUnitAIType() is not expected to be equal with NO_UNITAI");
	FAssert(NO_PLAYER != getOwnerINLINE());

	CvPlayer& kOwner = GET_PLAYER(getOwnerINLINE());

	bool bNeedLeader = false;
	for (int iI = 0; iI < MAX_CIV_TEAMS; iI++)
	{
		CvTeamAI& kLoopTeam = GET_TEAM((TeamTypes)iI);
		if (isEnemy((TeamTypes)iI))
		{
			if (kLoopTeam.countNumUnitsByArea(area()) > 0)
			{
				bNeedLeader = true;
				break;
			}
		}
	}

	CvUnit* pBestUnit = NULL;
	CvPlot* pBestPlot = NULL;

	// AI may use Warlords to create super-medic units
	CvUnit* pBestStrUnit = NULL;
	CvPlot* pBestStrPlot = NULL;

	CvUnit* pBestHealUnit = NULL;
	CvPlot* pBestHealPlot = NULL;

	if (bNeedLeader)
	{
		int iBestStrength = 0;
		int iBestHealing = 0;
		int iLoop;
		for (CvUnit* pLoopUnit = kOwner.firstUnit(&iLoop); pLoopUnit; pLoopUnit = kOwner.nextUnit(&iLoop))
		{
			for (uint iI = 0; iI < aeUnitAITypes.size(); iI++)
			{
				if (pLoopUnit->AI_getUnitAIType() == aeUnitAITypes[iI] || NO_UNITAI == aeUnitAITypes[iI])
				{
					if (canLead(pLoopUnit->plot(), pLoopUnit->getID()))
					{
						if (AI_plotValid(pLoopUnit->plot()))
						{
							if (!(pLoopUnit->plot()->isVisibleEnemyUnit(this)))
							{
								if (generatePath(pLoopUnit->plot(), 0, true))
								{
									// pick the unit with the highest current strength
									int iCombatStrength = pLoopUnit->currCombatStr(NULL, NULL);
									if (iCombatStrength > iBestStrength)
									{
										iBestStrength = iCombatStrength;
										pBestStrUnit = pLoopUnit;
										pBestStrPlot = getPathEndTurnPlot();
									}
									
									// or the unit with the best healing ability
									int iHealing = pLoopUnit->getSameTileHeal() + pLoopUnit->getAdjacentTileHeal();
									if (iHealing > iBestHealing)
									{
										iBestHealing = iHealing;
										pBestHealUnit = pLoopUnit;
										pBestHealPlot = getPathEndTurnPlot();
									}
									
									if (GC.getGame().getSorenRandNum(3, "AI Warlord mash unit") != 0)
									{
										pBestPlot = pBestStrPlot;
										pBestUnit = pBestStrUnit;
									}
									else
									{
										pBestPlot = pBestHealPlot;
										pBestUnit = pBestHealUnit;
									}
								}
							}
						}
					}
					break;
				}
			}
		}
	}

	if (pBestPlot)
	{
		if (atPlot(pBestPlot) && pBestUnit)
		{
			PAEAILogGreatReason(this, "%s", (pBestUnit == pBestStrUnit) ? "staerkste Einheit, Feinde im Gebiet" : "beste Heilung, Feinde im Gebiet");
			getGroup()->pushMission(MISSION_LEAD, pBestUnit->getID());
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}

// Returns true if a mission was pushed... 
// iMaxCounts = 1 would mean join a city if there's no existing joined GP of that type.
bool CvUnitAI::AI_join(int iMaxCount)
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	SpecialistTypes eBestSpecialist;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;
	int iCount;

	iBestValue = 0;
	pBestPlot = NULL;
	eBestSpecialist = NO_SPECIALIST;
	iCount = 0;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
			{
				if (generatePath(pLoopCity->plot(), 0, true))
				{
					for (iI = 0; iI < GC.getNumSpecialistInfos(); iI++)
					{
						bool bDoesJoin = false;
						SpecialistTypes eSpecialist = (SpecialistTypes)iI;
						if (m_pUnitInfo->getGreatPeoples(eSpecialist))
						{
							bDoesJoin = true;
						}
						if (bDoesJoin)
						{
							iCount += pLoopCity->getSpecialistCount(eSpecialist);
							// 7.23 angesiedelte Personen stehen bei den freien Spezialisten, die Obergrenze griff nie
							// Nur Grosse Personen, gebildete Sklaven regelt Python
							if (PAEIsGreatPerson(this))
							{
								iCount += pLoopCity->getFreeSpecialistCount(eSpecialist);
							}
							if (iCount >= iMaxCount)
							{
								return false;
							}
						}
						
						if (canJoin(pLoopCity->plot(), ((SpecialistTypes)iI)))
						{
							if (!GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(pLoopCity->plot(), 2))
							{
								iValue = pLoopCity->AI_specialistValue(((SpecialistTypes)iI), pLoopCity->AI_avoidGrowth(), false);
								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = getPathEndTurnPlot();
									eBestSpecialist = ((SpecialistTypes)iI);
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (eBestSpecialist != NO_SPECIALIST))
	{
		if (atPlot(pBestPlot))
		{
			PAEAILogGreatReason(this, "beste eigene Stadt, Wert %d, im Reich schon %d angesiedelt", iBestValue, iCount);
			getGroup()->pushMission(MISSION_JOIN, eBestSpecialist);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}

// Returns true if a mission was pushed... 
// iMaxCount = 1 would mean construct only if there are no existing buildings 
//   constructed by this GP type.
bool CvUnitAI::AI_construct(int iMaxCount, int iMaxSingleBuildingCount, int iThreshold)
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestConstructPlot;
	BuildingTypes eBestBuilding;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;
	int iCount;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestConstructPlot = NULL;
	eBestBuilding = NO_BUILDING;
	iCount = 0;
	
	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()) && pLoopCity->area() == area())
		{
			if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_CONSTRUCT, getGroup()) == 0)
				{
					if (generatePath(pLoopCity->plot(), 0, true))
					{
						for (iI = 0; iI < GC.getNumBuildingClassInfos(); iI++)
						{
							BuildingTypes eBuilding = (BuildingTypes)GC.getCivilizationInfo(getCivilizationType()).getCivilizationBuildings(iI);

							if (NO_BUILDING != eBuilding)
						{
							bool bDoesBuild = false;
							if ((m_pUnitInfo->getForceBuildings(eBuilding))
								|| (m_pUnitInfo->getBuildings(eBuilding)))
							{
								bDoesBuild = true;
							}
							
							if (bDoesBuild && (pLoopCity->getNumBuilding(eBuilding) > 0))
							{
								iCount++;
								if (iCount >= iMaxCount)
								{
									return false;
								}
							}
							
							if (bDoesBuild && GET_PLAYER(getOwnerINLINE()).getBuildingClassCount((BuildingClassTypes)GC.getBuildingInfo(eBuilding).getBuildingClassType()) < iMaxSingleBuildingCount)
							{
								if (canConstruct(pLoopCity->plot(), eBuilding))
								{
									iValue = pLoopCity->AI_buildingValue(eBuilding);

									if ((iValue > iThreshold) && (iValue > iBestValue))
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestConstructPlot = pLoopCity->plot();
											eBestBuilding = eBuilding;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestConstructPlot != NULL) && (eBestBuilding != NO_BUILDING))
	{
		if (atPlot(pBestConstructPlot))
		{
			PAEAILogGreatReason(this, "bestes Gebaeude, Wert %d, solche Gebaeude im Reich schon %d", iBestValue, iCount);
			getGroup()->pushMission(MISSION_CONSTRUCT, eBestBuilding);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_CONSTRUCT, pBestConstructPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_switchHurry()
{
	CvCity* pCity;
	BuildingTypes eBestBuilding;
	int iValue;
	int iBestValue;
	int iI;

	pCity = plot()->getPlotCity();

	if ((pCity == NULL) || (pCity->getOwnerINLINE() != getOwnerINLINE()))
	{
		return false;
	}

	iBestValue = 0;
	eBestBuilding = NO_BUILDING;

	for (iI = 0; iI < GC.getNumBuildingClassInfos(); iI++)
	{
		if (isWorldWonderClass((BuildingClassTypes)iI))
		{
			BuildingTypes eBuilding = (BuildingTypes)GC.getCivilizationInfo(getCivilizationType()).getCivilizationBuildings(iI);

			if (NO_BUILDING != eBuilding)
		{
				if (pCity->canConstruct(eBuilding))
			{
					if (pCity->getBuildingProduction(eBuilding) == 0)
				{
						if (getMaxHurryProduction(pCity) >= pCity->getProductionNeeded(eBuilding))
					{
							iValue = pCity->AI_buildingValue(eBuilding);

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
								eBestBuilding = eBuilding;
							}
						}
					}
				}
			}
		}
	}

	if (eBestBuilding != NO_BUILDING)
	{
		pCity->pushOrder(ORDER_CONSTRUCT, eBestBuilding, -1, false, false, false);

		if (pCity->getProductionBuilding() == eBestBuilding)
		{
			if (canHurry(plot()))
			{
				PAEAILogGreatReason(this, "Weltwunder sofort fertig, Wert %d", iBestValue);
				getGroup()->pushMission(MISSION_HURRY);
				return true;
			}
		}

		FAssert(false);
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_hurry()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestHurryPlot;
	bool bHurry;
	int iTurnsLeft;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestHurryPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (canHurry(pLoopCity->plot()))
			{
				if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_HURRY, getGroup()) == 0)
					{
						if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
						{
							bHurry = false;

							if (pLoopCity->isProductionBuilding())
							{
								if (isWorldWonderClass((BuildingClassTypes)(GC.getBuildingInfo(pLoopCity->getProductionBuilding()).getBuildingClassType())))
								{
									bHurry = true;
								}
							}

							if (bHurry)
							{
								iTurnsLeft = pLoopCity->getProductionTurnsLeft();

								iTurnsLeft -= iPathTurns;

								if (iTurnsLeft > 8)
								{
									iValue = iTurnsLeft;

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestHurryPlot = pLoopCity->plot();
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestHurryPlot != NULL))
	{
		if (atPlot(pBestHurryPlot))
		{
			PAEAILogGreatReason(this, "Weltwunder haette noch %d Runden gebraucht", iBestValue);
			getGroup()->pushMission(MISSION_HURRY);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_HURRY, pBestHurryPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_greatWork()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestGreatWorkPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestGreatWorkPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (canGreatWork(pLoopCity->plot()))
			{
				if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_GREAT_WORK, getGroup()) == 0)
					{
						if (generatePath(pLoopCity->plot(), 0, true))
						{
							iValue = pLoopCity->AI_calculateCulturePressure(true);
							iValue -= ((100 * pLoopCity->getCulture(pLoopCity->getOwnerINLINE())) / std::max(1, getGreatWorkCulture(pLoopCity->plot())));
							if (iValue > 0)
							{
								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = getPathEndTurnPlot();
									pBestGreatWorkPlot = pLoopCity->plot();
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestGreatWorkPlot != NULL))
	{
		if (atPlot(pBestGreatWorkPlot))
		{
			PAEAILogGreatReason(this, "Stadt unter Kulturdruck, Wert %d", iBestValue);
			getGroup()->pushMission(MISSION_GREAT_WORK);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_GREAT_WORK, pBestGreatWorkPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_offensiveAirlift()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pTargetCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}

	if (area()->getTargetCity(getOwnerINLINE()) != NULL)
	{
		return false;
	}

	pCity = plot()->getPlotCity();

	if (pCity == NULL)
	{
		return false;
	}

	if (pCity->getMaxAirlift() == 0)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (pLoopCity->area() != pCity->area())
		{
			if (canAirliftAt(pCity->plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
			{
				pTargetCity = pLoopCity->area()->getTargetCity(getOwnerINLINE());

				if (pTargetCity != NULL)
				{
					AreaAITypes eAreaAIType = pTargetCity->area()->getAreaAIType(getTeam());
					if (((eAreaAIType == AREAAI_OFFENSIVE) || (eAreaAIType == AREAAI_DEFENSIVE) || (eAreaAIType == AREAAI_MASSING))
						|| pTargetCity->AI_isDanger())
					{
						iValue = 10000;

						iValue *= (GET_PLAYER(getOwnerINLINE()).AI_militaryWeight(pLoopCity->area()) + 10);
						iValue /= (GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(pLoopCity->area(), AI_getUnitAIType()) + 10);

						iValue += std::max(1, ((GC.getMapINLINE().maxStepDistance() * 2) - GC.getMapINLINE().calculatePathDistance(pLoopCity->plot(), pTargetCity->plot())));
						
						if (AI_getUnitAIType() == UNITAI_PARADROP)
						{
							CvCity* pNearestEnemyCity = GC.getMapINLINE().findCity(pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE(), NO_PLAYER, NO_TEAM, false, false, getTeam());

							if (pNearestEnemyCity != NULL)
							{
								int iDistance = plotDistance(pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE(), pNearestEnemyCity->getX_INLINE(), pNearestEnemyCity->getY_INLINE());
								if (iDistance <= getDropRange())
								{
									iValue *= 5;
								}
							}
						}

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = pLoopCity->plot();
							FAssert(pLoopCity != pCity);
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRLIFT, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_paradrop(int iRange)
{
	PROFILE_FUNC();

	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}
	int iParatrooperCount = plot()->plotCount(PUF_isUnitAIType, UNITAI_PARADROP, -1, getOwnerINLINE());
	FAssert(iParatrooperCount > 0);

	CvPlot* pPlot = plot();

	if (!canParadrop(pPlot))
	{
		return false;
	}

	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;

	int iSearchRange = AI_searchRange(iRange);

	for (int iDX = -iSearchRange; iDX <= iSearchRange; ++iDX)
	{
		for (int iDY = -iSearchRange; iDY <= iSearchRange; ++iDY)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (isPotentialEnemy(pLoopPlot->getTeam(), pLoopPlot))
				{
					if (canParadropAt(pPlot, pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE()))
					{
						int iValue = 0;

						PlayerTypes eTargetPlayer = pLoopPlot->getOwnerINLINE();
						FAssert(NO_PLAYER != eTargetPlayer);
/************************************************************************************************/
/* UNOFFICIAL_PATCH                       08/01/08                                jdog5000      */
/*                                                                                              */
/* Bugfix                                                                                       */
/************************************************************************************************/
/* original BTS code
						if (NO_BONUS != pLoopPlot->getBonusType())
						{
							iValue += GET_PLAYER(eTargetPlayer).AI_bonusVal(pLoopPlot->getBonusType()) - 10;
						}
*/
						// Bonus values for bonuses the AI has are less than 10 for non-strategic resources... since this is
						// in the AI territory they probably have it
						if (NO_BONUS != pLoopPlot->getNonObsoleteBonusType(getTeam()))
						{
							iValue += std::max(1,GET_PLAYER(eTargetPlayer).AI_bonusVal(pLoopPlot->getBonusType()) - 10);
						}
/************************************************************************************************/
/* UNOFFICIAL_PATCH                        END                                                  */
/************************************************************************************************/

						for (int i = -1; i <= 1; ++i)
						{
							for (int j = -1; j <= 1; ++j)
							{
								CvPlot* pAdjacentPlot = plotXY(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), i, j);
								if (NULL != pAdjacentPlot)
								{
									CvCity* pAdjacentCity = pAdjacentPlot->getPlotCity();

									if (NULL != pAdjacentCity)
									{
										if (pAdjacentCity->getOwnerINLINE() == eTargetPlayer)
										{
											int iAttackerCount = GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pAdjacentPlot, true);
											int iDefenderCount = pAdjacentPlot->getNumVisibleEnemyDefenders(this);
											iValue += 20 * (AI_attackOdds(pAdjacentPlot, true) - ((50 * iDefenderCount) / (iParatrooperCount + iAttackerCount)));
										}
									}
								}
							}
						}
						
						if (iValue > 0)
						{
							iValue += pLoopPlot->defenseModifier(getTeam(), ignoreBuildingDefense());

							CvUnit* pInterceptor = bestInterceptor(pLoopPlot);
							if (NULL != pInterceptor)
							{
								int iInterceptProb = isSuicide() ? 100 : pInterceptor->currInterceptionProbability();

								iInterceptProb *= std::max(0, (100 - evasionProbability()));
								iInterceptProb /= 100;

								iValue *= std::max(0, 100 - iInterceptProb / 2);
								iValue /= 100;
							}
						}

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = pLoopPlot;

							FAssert(pBestPlot != pPlot);
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_PARADROP, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_protect(int iOddsThreshold)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
			{
				if (pLoopPlot->isVisibleEnemyUnit(this))
				{
					if (!atPlot(pLoopPlot) && generatePath(pLoopPlot, 0, true) && !AI_isBaitPlot(pLoopPlot)) // 7.24 kein Koeder
					{
						iValue = getGroup()->AI_attackOdds(pLoopPlot, true);

						if (iValue >= AI_finalOddsThreshold(pLoopPlot, iOddsThreshold))
						{
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
								FAssert(!atPlot(pBestPlot));
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_patrol()
{
	PROFILE_FUNC();

	CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;

	for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
	{
		pAdjacentPlot = plotDirection(getX_INLINE(), getY_INLINE(), ((DirectionTypes)iI));

		if (pAdjacentPlot != NULL)
		{
			if (AI_plotValid(pAdjacentPlot))
			{
				if (!(pAdjacentPlot->isVisibleEnemyUnit(this)))
				{
					if (generatePath(pAdjacentPlot, 0, true))
					{
						iValue = (1 + GC.getGameINLINE().getSorenRandNum(10000, "AI Patrol"));

						if (isBarbarian())
						{
							if (!(pAdjacentPlot->isOwned()))
							{
								iValue += 20000;
							}

							if (!(pAdjacentPlot->isAdjacentOwned()))
							{
								iValue += 10000;
							}
						}
						else
						{
							if (pAdjacentPlot->isRevealedGoody(getTeam()))
							{
								iValue += 100000;
							}

							if (pAdjacentPlot->getOwnerINLINE() == getOwnerINLINE())
							{
								iValue += 10000;
							}
						}

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = getPathEndTurnPlot();
							FAssert(!atPlot(pBestPlot));
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_defend()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	if (AI_defendPlot(plot()))
	{
		getGroup()->pushMission(MISSION_SKIP);
		return true;
	}

	iSearchRange = AI_searchRange(1);

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (AI_defendPlot(pLoopPlot))
					{
						if (!(pLoopPlot->isVisibleEnemyUnit(this)))
						{
							if (!atPlot(pLoopPlot) && generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								if (iPathTurns <= 1)
								{
									iValue = (1 + GC.getGameINLINE().getSorenRandNum(10000, "AI Defend"));

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = pLoopPlot;
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_safety()
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	CvUnit* pHeadUnit;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iCount;
	int iPass;
	int iDX, iDY;

	iSearchRange = AI_searchRange(1);

	iBestValue = 0;
	pBestPlot = NULL;

	for (iPass = 0; iPass < 2; iPass++)
	{
		for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
		{
			for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
			{
				pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

				if (pLoopPlot != NULL)
				{
					if (AI_plotValid(pLoopPlot))
					{
						if (!(pLoopPlot->isVisibleEnemyUnit(this)))
						{
							if (generatePath(pLoopPlot, ((iPass > 0) ? MOVE_IGNORE_DANGER : 0), true, &iPathTurns))
							{
								if (iPathTurns <= 1)
								{
									iCount = 0;

									pUnitNode = pLoopPlot->headUnitNode();

									while (pUnitNode != NULL)
									{
										pLoopUnit = ::getUnit(pUnitNode->m_data);
										pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);

										if (pLoopUnit->getOwnerINLINE() == getOwnerINLINE())
										{
											if (pLoopUnit->canDefend())
											{
												pHeadUnit = pLoopUnit->getGroup()->getHeadUnit();
												FAssert(pHeadUnit != NULL);
												FAssert(getGroup()->getHeadUnit() == this);

												if (pHeadUnit != this)
												{
													if (pHeadUnit->isWaiting() || !(pHeadUnit->canMove()))
													{
														FAssert(pLoopUnit != this);
														FAssert(pHeadUnit != getGroup()->getHeadUnit());
														iCount++;
													}
												}
											}
										}
									}

									iValue = (iCount * 100);

									iValue += pLoopPlot->defenseModifier(getTeam(), false);

									if (atPlot(pLoopPlot))
									{
										iValue += 50;
									}
									else
									{
										iValue += GC.getGameINLINE().getSorenRandNum(50, "AI Safety");
									}

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = pLoopPlot;
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), ((iPass > 0) ? MOVE_IGNORE_DANGER : 0));
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_hide()
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	CvUnit* pHeadUnit;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	bool bValid;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iCount;
	int iDX, iDY;
	int iI;

	if (getInvisibleType() == NO_INVISIBLE)
	{
		return false;
	}

	iSearchRange = AI_searchRange(1);

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					bValid = true;

					for (iI = 0; iI < MAX_TEAMS; iI++)
					{
						if (GET_TEAM((TeamTypes)iI).isAlive())
						{
							if (pLoopPlot->isInvisibleVisible(((TeamTypes)iI), getInvisibleType()))
							{
								bValid = false;
								break;
							}
						}
					}

					if (bValid)
					{
						if (!(pLoopPlot->isVisibleEnemyUnit(this)))
						{
							if (generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								if (iPathTurns <= 1)
								{
									iCount = 1;

									pUnitNode = pLoopPlot->headUnitNode();

									while (pUnitNode != NULL)
									{
										pLoopUnit = ::getUnit(pUnitNode->m_data);
										pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);

										if (pLoopUnit->getOwnerINLINE() == getOwnerINLINE())
										{
											if (pLoopUnit->canDefend())
											{
												pHeadUnit = pLoopUnit->getGroup()->getHeadUnit();
												FAssert(pHeadUnit != NULL);
												FAssert(getGroup()->getHeadUnit() == this);

												if (pHeadUnit != this)
												{
													if (pHeadUnit->isWaiting() || !(pHeadUnit->canMove()))
													{
														FAssert(pLoopUnit != this);
														FAssert(pHeadUnit != getGroup()->getHeadUnit());
														iCount++;
													}
												}
											}
										}
									}

									iValue = (iCount * 100);

									iValue += pLoopPlot->defenseModifier(getTeam(), false);

									if (atPlot(pLoopPlot))
									{
										iValue += 50;
									}
									else
									{
										iValue += GC.getGameINLINE().getSorenRandNum(50, "AI Hide");
									}

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = pLoopPlot;
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_goody(int iRange)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
//	CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;
//	int iI;

	if (isBarbarian())
	{
		return false;
	}

	iSearchRange = AI_searchRange(iRange);

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot->isRevealedGoody(getTeam()))
					{
						if (!(pLoopPlot->isVisibleEnemyUnit(this)))
						{
							if (!atPlot(pLoopPlot) && generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								if (iPathTurns <= iRange)
								{
									iValue = (1 + GC.getGameINLINE().getSorenRandNum(10000, "AI Goody"));

									iValue /= (iPathTurns + 1);

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_explore()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	//CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestExplorePlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	//int iI, iJ;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestExplorePlot = NULL;
	
	bool bNoContact = (GC.getGameINLINE().countCivTeamsAlive() > GET_TEAM(getTeam()).getHasMetCivCount(true));

	for (int iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		PROFILE("AI_explore 1");

		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			iValue = 0;

			if (pLoopPlot->isRevealedGoody(getTeam()))
			{
				iValue += 100000;
			}

			// PAE, BTS getSorenRandNum 4
			if (iValue > 0 || GC.getGameINLINE().getSorenRandNum(5, "AI make explore faster ;)") == 0)
			{

				if (!(pLoopPlot->isRevealed(getTeam(), false)))
				{
					iValue += 10000;
				}

				// PAE saves 15% turn time
				/*
				if (pLoopPlot->isRevealed(getTeam(), false))
				{
					// XXX is this too slow?
					for (int iJ = 0; iJ < NUM_DIRECTION_TYPES; iJ++)
					{
						PROFILE("AI_explore 2");

						pAdjacentPlot = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), ((DirectionTypes)iJ));

						if (pAdjacentPlot != NULL)
						{
							if (!(pAdjacentPlot->isRevealed(getTeam(), false)))
							{
								iValue += 1000;
							}
							else if (bNoContact)
							{
								if (pAdjacentPlot->getRevealedTeam(getTeam(), false) != pAdjacentPlot->getTeam())
								{
									iValue += 100;
								}
							}
						}
					}
				}
				*/

				if (iValue > 0)
				{
					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_EXPLORE, getGroup(), 3) == 0)
						{
							if (!atPlot(pLoopPlot) && generatePath(pLoopPlot, MOVE_NO_ENEMY_TERRITORY, true, &iPathTurns))
							{
								iValue += GC.getGameINLINE().getSorenRandNum(250 * abs(xDistance(getX_INLINE(), pLoopPlot->getX_INLINE())) + abs(yDistance(getY_INLINE(), pLoopPlot->getY_INLINE())), "AI explore");

								if (pLoopPlot->isAdjacentToLand())
								{
									iValue += 10000;
								}

								if (pLoopPlot->isOwned())
								{
									iValue += 5000;
								}

								iValue /= 3 + std::max(1, iPathTurns);

								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = pLoopPlot->isRevealedGoody(getTeam()) ? getPathEndTurnPlot() : pLoopPlot;
									pBestExplorePlot = pLoopPlot;
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestExplorePlot != NULL))
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), MOVE_NO_ENEMY_TERRITORY, false, false, MISSIONAI_EXPLORE, pBestExplorePlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_exploreRange(int iRange)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestExplorePlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;
	int iI;

	iSearchRange = AI_searchRange(iRange);

	iBestValue = 0;
	pBestPlot = NULL;
	pBestExplorePlot = NULL;

	int iImpassableCount = GET_PLAYER(getOwnerINLINE()).AI_unitImpassableCount(getUnitType());

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			PROFILE("AI_exploreRange 1");

			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					iValue = 0;

					if (pLoopPlot->isRevealedGoody(getTeam()))
					{
						iValue += 100000;
					}

					if (!(pLoopPlot->isRevealed(getTeam(), false)))
					{
						iValue += 10000;
					}

					for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
					{
						PROFILE("AI_exploreRange 2");

						pAdjacentPlot = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), ((DirectionTypes)iI));

						if (pAdjacentPlot != NULL)
						{
							if (!(pAdjacentPlot->isRevealed(getTeam(), false)))
							{
								iValue += 1000;
							}
						}
					}


					if (iValue > 0)
					{
						if (!(pLoopPlot->isVisibleEnemyUnit(this)))
						{
							PROFILE("AI_exploreRange 3");

							if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_EXPLORE, getGroup(), 3) == 0)
							{
								PROFILE("AI_exploreRange 4");

								if (!atPlot(pLoopPlot) && generatePath(pLoopPlot, MOVE_NO_ENEMY_TERRITORY, true, &iPathTurns))
								{
									if (iPathTurns <= iRange)
									{
										iValue += GC.getGameINLINE().getSorenRandNum(10000, "AI Explore");

										if (pLoopPlot->isAdjacentToLand())
										{
											iValue += 10000;
										}

										if (pLoopPlot->isOwned())
										{
											iValue += 5000;
										}
										
										if (!isHuman())
										{
											int iDirectionModifier = 100;

											if (AI_getUnitAIType() == UNITAI_EXPLORE_SEA && iImpassableCount == 0)
											{
												iDirectionModifier += (50 * (abs(iDX) + abs(iDY))) / iSearchRange;
												if (GC.getGame().circumnavigationAvailable())
												{
													if (GC.getMap().isWrapX())
													{
														if ((iDX * ((AI_getBirthmark() % 2 == 0) ? 1 : -1)) > 0)
														{
															iDirectionModifier *= 150 + ((iDX * 100) / iSearchRange);
														}
														else
														{
															iDirectionModifier /= 2;
														}
													}
													if (GC.getMap().isWrapY())
													{
														if ((iDY * (((AI_getBirthmark() >> 1) % 2 == 0) ? 1 : -1)) > 0)
														{
															iDirectionModifier *= 150 + ((iDY * 100) / iSearchRange);
														}
														else
														{
															iDirectionModifier /= 2;
														}
													}
												}
												iValue *= iDirectionModifier;
												iValue /= 100;
											}
										}

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											if (getDomainType() == DOMAIN_LAND)
											{
												pBestPlot = getPathEndTurnPlot();
											}
											else
											{
												pBestPlot = pLoopPlot;
											}
											pBestExplorePlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestExplorePlot != NULL))
	{
		PROFILE("AI_exploreRange 5");

		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), MOVE_NO_ENEMY_TERRITORY, false, false, MISSIONAI_EXPLORE, pBestExplorePlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_targetCity(int iFlags)
{
	PROFILE_FUNC();

	CvCity* pTargetCity;
	CvCity* pLoopCity;
	CvCity* pBestCity;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;

	iBestValue = 0;
	pBestCity = NULL;

	// 7.23 nicht allein gegen Staedte eines Volkes: mindestens 2 Einheiten, die angreifen koennen
	// (Diadochen: Gallien schickte einzelne Angreifer gegen Tungrer, Seleukia gegen Alexandreia, danach Rueckzug)
	// Lemming-Zug (MOVE_THROUGH_ENEMY) und Barbaren wie bisher
	if (!isBarbarian() && 0 == (iFlags & MOVE_THROUGH_ENEMY) && PAEGroupAttackers(getGroup()) < 2)
	{
		return false;
	}

	pTargetCity = area()->getTargetCity(getOwnerINLINE());

	if (pTargetCity != NULL && !PAESiegeRetreatBlocks(this, pTargetCity)) // 7.23
	{
		if (AI_potentialEnemy(pTargetCity->getTeam(), pTargetCity->plot()))
		{
			if (!atPlot(pTargetCity->plot()) && generatePath(pTargetCity->plot(), iFlags, true))
			{
				pBestCity = pTargetCity;
			}
		}
	}

	if (pBestCity == NULL)
	{
		for (iI = 0; iI < MAX_CIV_PLAYERS; iI++)
		{
			if (GET_PLAYER((PlayerTypes)iI).isAlive())
			{
				for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
				{
					if (AI_plotValid(pLoopCity->plot()) && AI_potentialEnemy(GET_PLAYER((PlayerTypes)iI).getTeam(), pLoopCity->plot()) && !PAESiegeRetreatBlocks(this, pLoopCity)) // 7.23
					{
						if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), iFlags, true, &iPathTurns))
						{
							iValue = 0;
							if (AI_getUnitAIType() == UNITAI_ATTACK_CITY) //lemming?
							{
								iValue = GET_PLAYER(getOwnerINLINE()).AI_targetCityValue(pLoopCity, false, false);
							}
							else
							{
								iValue = GET_PLAYER(getOwnerINLINE()).AI_targetCityValue(pLoopCity, true, true);
							}

							iValue *= 1000;
							
							if ((area()->getAreaAIType(getTeam()) == AREAAI_DEFENSIVE))
							{
								if (pLoopCity->calculateCulturePercent(getOwnerINLINE()) < 75)
								{
									iValue /= 2;
								}
							}

							iValue = GET_PLAYER(getOwnerINLINE()).AI_targetCityDefenseScale(pLoopCity, iValue); // 7.23
							iValue /= (4 + iPathTurns*iPathTurns);

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestCity = pLoopCity;
							}
						}
					}
				}
			}
		}
	}

	if (pBestCity != NULL)
	{
		return AI_goToTargetCity(pBestCity, iFlags);
	}

	return false;
}


// 7.23 Zug zur Zielstadt, aus AI_targetCity ausgelagert
bool CvUnitAI::AI_goToTargetCity(CvCity* pBestCity, int iFlags)
{
	CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	// 7.23 nach Rueckzug 10 Runden nur mit deutlich mehr Angreifern zurueck, ausser zum Ziel des Barbarenzugs
	if (pBestCity != NULL && pBestCity != GET_PLAYER(getOwnerINLINE()).AI_getBarbCampaignTarget() && PAESiegeRetreatBlocks(this, pBestCity))
	{
		return false;
	}

	if (pBestCity != NULL)
	{
		iBestValue = 0;
		pBestPlot = NULL;

		if (0 == (iFlags & MOVE_THROUGH_ENEMY))
		{
			for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
			{
				pAdjacentPlot = plotDirection(pBestCity->getX_INLINE(), pBestCity->getY_INLINE(), ((DirectionTypes)iI));

				if (pAdjacentPlot != NULL)
				{
					if (AI_plotValid(pAdjacentPlot))
					{
						if (!(pAdjacentPlot->isVisibleEnemyUnit(this)))
						{
							if (generatePath(pAdjacentPlot, iFlags, true, &iPathTurns))
							{
								iValue = std::max(0, (pAdjacentPlot->defenseModifier(getTeam(), false) + 100));

								if (!(pAdjacentPlot->isRiverCrossing(directionXY(pAdjacentPlot, pBestCity->plot()))))
								{
									iValue += (12 * -(GC.getRIVER_ATTACK_MODIFIER()));
								}
								else
								{
									iValue /= 3; // 7.23 Angriff ueber den Fluss meiden, lieber eine andere Seite der Stadt
								}

								if (!isEnemy(pAdjacentPlot->getTeam(), pAdjacentPlot))
								{
									iValue += 100;                                
								}

								iValue = std::max(1, iValue);

								iValue *= 1000;

								iValue /= (iPathTurns + 1);

								// PAE: eigenes Feld neben der Zielstadt bevorzugen (kein Seitwaerts-Wechseln)
								if (atPlot(pAdjacentPlot)) iValue *= 2;
								// PAE end

								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = getPathEndTurnPlot();
								}
							}
						}
					}
				}
			}
		}


		else
		{
			pBestPlot =  pBestCity->plot();
		}

		if (pBestPlot != NULL)
		{
			FAssert(!(pBestCity->at(pBestPlot)) || 0 != (iFlags & MOVE_THROUGH_ENEMY)); // no suicide missions...

			if (!atPlot(pBestPlot))
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), iFlags);
				return true;
			}

			// PAE: Schon auf dem besten Feld neben der Zielstadt -> angreifen, wenn die Staerke reicht, sonst stehen bleiben statt zurueckzuweichen
			else if (plotDistance(getX_INLINE(), getY_INLINE(), pBestCity->getX_INLINE(), pBestCity->getY_INLINE()) == 1)
			{
				if (AI_stackAttackCity(1, 80, true))
				{
					return true;
				}
				getGroup()->pushMission(MISSION_SKIP);
				return true;
			}

		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_targetBarbCity()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvCity* pBestCity;
	CvPlot* pAdjacentPlot;
	CvPlot* pBestPlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;

	if (isBarbarian())
	{
		return false;
	}

	// 7.23 nicht allein in fremdes Land: mindestens 2 Einheiten, die angreifen koennen
	// (Iberer schickten einzelne Bogenschuetzen zur Barbarenstadt und verloren sie)
	if (PAEGroupAttackers(getGroup()) < 2)
	{
		return false;
	}

	iBestValue = 0;
	pBestCity = NULL;

	for (pLoopCity = GET_PLAYER(BARBARIAN_PLAYER).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(BARBARIAN_PLAYER).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (pLoopCity->isRevealed(getTeam(), false))
			{
				// 7.23 nach Rueckzug 10 Runden nur mit deutlich mehr Angreifern zurueck
				if (PAESiegeRetreatBlocks(this, pLoopCity))
				{
					continue;
				}
				// 7.23 Stadt kommt bald durch Kultur, nicht hinziehen, ausser der Stapel steht schon davor
				if (plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()) > 2
					&& GET_PLAYER(getOwnerINLINE()).AI_cultureFlipTurns(pLoopCity, 50) != -1)
				{
					continue;
				}
				if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
				{
					if (iPathTurns < 10)
					{
						iValue = GET_PLAYER(getOwnerINLINE()).AI_targetCityValue(pLoopCity, false);

						iValue *= 1000;

						iValue /= (iPathTurns + 1);

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestCity = pLoopCity;
						}
					}
				}
			}
		}
	}

	if (pBestCity != NULL)
	{
		iBestValue = 0;
		pBestPlot = NULL;

		for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
		{
			pAdjacentPlot = plotDirection(pBestCity->getX_INLINE(), pBestCity->getY_INLINE(), ((DirectionTypes)iI));

			if (pAdjacentPlot != NULL)
			{
				if (AI_plotValid(pAdjacentPlot))
				{
					if (!(pAdjacentPlot->isVisibleEnemyUnit(this)))
					{
						if (generatePath(pAdjacentPlot, 0, true, &iPathTurns))
						{
							iValue = std::max(0, (pAdjacentPlot->defenseModifier(getTeam(), false) + 100));

							if (!(pAdjacentPlot->isRiverCrossing(directionXY(pAdjacentPlot, pBestCity->plot()))))
							{
								iValue += (10 * -(GC.getRIVER_ATTACK_MODIFIER()));
							}

							iValue = std::max(1, iValue);

							iValue *= 1000;

							iValue /= (iPathTurns + 1);

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
							}
						}
					}
				}
			}
		}

		if (pBestPlot != NULL)
		{
			FAssert(!(pBestCity->at(pBestPlot))); // no suicide missions...
			if (atPlot(pBestPlot))
			{
				getGroup()->pushMission(MISSION_SKIP);
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
				return true;
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_bombardCity()
{
	CvCity* pBombardCity;

	if (canBombard(plot()))
	{
		pBombardCity = bombardTarget(plot());
		FAssertMsg(pBombardCity != NULL, "BombardCity is not assigned a valid value");

		// do not bombard cities with no defenders
		int iDefenderStrength = pBombardCity->plot()->AI_sumStrength(NO_PLAYER, getOwnerINLINE(), DOMAIN_LAND, /*bDefensiveBonuses*/ true, /*bTestAtWar*/ true, false);
		if (iDefenderStrength == 0)
		{
			return false;
		}
		
		// do not bombard cities if we have overwelming odds
		int iAttackOdds = getGroup()->AI_attackOdds(pBombardCity->plot(), /*bPotentialEnemy*/ true);
		if (iAttackOdds > 95)
		{
			return false;
		}
		
		// could also do a compare stacks call here if we wanted, the downside of that is that we may just have a lot more units
		// we may not want to suffer high casualties just to save a turn
		//getGroup()->AI_compareStacks(pBombardCity->plot(), /*bPotentialEnemy*/ true, /*bCheckCanAttack*/ true, /*bCheckCanMove*/ true);
		//int iOurStrength = pBombardCity->plot()->AI_sumStrength(getOwnerINLINE(), NO_PLAYER, DOMAIN_LAND, false, false, false)
		
		if (pBombardCity->getDefenseDamage() < ((GC.getMAX_CITY_DEFENSE_DAMAGE() * 3) / 4))
		{
			getGroup()->pushMission(MISSION_BOMBARD);
			return true;
		}
	}

	return false;
}


// 7.23 Fernangriff macht nur Schaden, solange das Ziel unter der Schadensgrenze des Schuetzen liegt
// (airCombatLimit). Darueber kein Schuss mehr, die Einheit greift normal an
static bool PAERangeStrikeUseful(const CvUnit* pUnit, const CvPlot* pFromPlot, int iX, int iY)
{
	if (!pUnit->canRangeStrikeAt(pFromPlot, iX, iY))
	{
		return false;
	}
	CvPlot* pTarget = GC.getMapINLINE().plotINLINE(iX, iY);
	CvUnit* pDef = (pTarget != NULL) ? pTarget->getBestDefender(NO_PLAYER, pUnit->getOwnerINLINE(), pUnit, true) : NULL; // wie airStrikeTarget
	return (pDef != NULL && !pDef->isDead() && pDef->getDamage() < pUnit->airCombatLimit());
}

// 7.23 Zwei Stapel vor einer Stadt: Fernstapel mit Wache jenseits eines Flusses, Nahkampfstapel ohne Fluss.
// Ausfall gegen die Fernkaempfer zahlt RIVER_ATTACK_MODIFIER -50, ihr Schuss kennt keinen Flussabzug (iAirRange 1)
static bool PAEIsRangedUnit(const CvUnit* pUnit)
{
	static UnitCombatTypes eSiege = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SIEGE");
	return (pUnit->getDomainType() == DOMAIN_LAND && pUnit->airRange() > 0 && pUnit->airBaseCombatStr() > 0 && pUnit->getUnitCombatType() != eSiege);
}

// 7.23 zwei Stapel erst ab Schwierigkeit Edelmann, darunter belagert die KI mit einem Stapel wie bisher
static bool PAETwoStackSiege()
{
	static HandicapTypes eNoble = (HandicapTypes)PAE_INFO_TYPE("HANDICAP_NOBLE");
	return (eNoble == NO_HANDICAP || GC.getGameINLINE().getHandicapType() >= eNoble);
}

static bool PAEIsSiegeGuardType(const CvUnit* pUnit)
{
	static UnitCombatTypes eSpear = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SPEARMAN");
	static UnitCombatTypes eAxe = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_AXEMAN");
	return (pUnit->getUnitCombatType() == eSpear || pUnit->getUnitCombatType() == eAxe);
}

static bool PAERiverBetween(const CvPlot* pPlot, const CvPlot* pCityPlot)
{
	return pPlot->isRiverCrossing(directionXY(pPlot, pCityPlot));
}

// Ziel des Schuetzen schon an seiner Schadensgrenze, unabhaengig davon, ob er diese Runde noch schiessen kann
static bool PAERangeTargetCapped(const CvUnit* pUnit, const CvPlot* pCityPlot)
{
	CvUnit* pDef = pCityPlot->getBestDefender(NO_PLAYER, pUnit->getOwnerINLINE(), pUnit, true);
	return (pDef == NULL || pDef->getDamage() >= pUnit->airCombatLimit());
}

// Feld des Nahkampfstapels: Nachbarfeld der Stadt mit den meisten eigenen Stadtangreifern ohne Fernkampf
static CvPlot* PAEMainSiegePlot(const CvPlot* pCityPlot, PlayerTypes eOwner, const CvPlot* pExclude)
{
	CvPlot* pBest = NULL;
	int iBest = 0;
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdj = plotDirection(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE(), (DirectionTypes)iDir);
		if (pAdj == NULL || pAdj == pExclude || pAdj->isWater())
		{
			continue;
		}
		int iCount = 0;
		for (CLLNode<IDInfo>* pNode = pAdj->headUnitNode(); pNode != NULL; pNode = pAdj->nextUnitNode(pNode))
		{
			CvUnit* pUnit = ::getUnit(pNode->m_data);
			if (pUnit != NULL && pUnit->getOwnerINLINE() == eOwner && pUnit->AI_getUnitAIType() == UNITAI_ATTACK_CITY && pUnit->canAttack() && !PAEIsRangedUnit(pUnit))
			{
				iCount++;
			}
		}
		if (iCount > iBest)
		{
			iBest = iCount;
			pBest = pAdj;
		}
	}
	return pBest;
}

// Eigene Fernkaempfer auf allen Nachbarfeldern der Stadt schiessen, ausser die Gruppe pExclude; vor dem Sturm
static int PAEFireRangedNeighbours(CvPlot* pCityPlot, PlayerTypes eOwner, const CvSelectionGroup* pExclude)
{
	int iFired = 0;
	if (!PAETwoStackSiege())
	{
		return 0;
	}
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdj = plotDirection(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE(), (DirectionTypes)iDir);
		if (pAdj == NULL)
		{
			continue;
		}
		std::vector<CvUnit*> apShooters;
		for (CLLNode<IDInfo>* pNode = pAdj->headUnitNode(); pNode != NULL; pNode = pAdj->nextUnitNode(pNode))
		{
			CvUnit* pUnit = ::getUnit(pNode->m_data);
			if (pUnit != NULL && pUnit->getOwnerINLINE() == eOwner && !pUnit->isHuman() && pUnit->getGroup() != pExclude && PAEIsRangedUnit(pUnit))
			{
				apShooters.push_back(pUnit);
			}
		}
		for (int i = 0; i < (int)apShooters.size(); i++)
		{
			if (pCityPlot->isCity() && PAERangeStrikeUseful(apShooters[i], pAdj, pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE())
				&& apShooters[i]->rangeStrike(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()))
			{
				iFired++;
			}
		}
	}
	if (iFired > 0 && pCityPlot->isCity())
	{
		GET_PLAYER(eOwner).AI_noteRangedSiege(pCityPlot);
	}
	return iFired;
}

// 7.23 Stapel neben der Stadt teilen: mindestens 2 wirksame Fernkaempfer mit 1 Wache (Speer oder Axt, ab 4 Verteidigern 2)
// auf ein Nachbarfeld mit Fluss dazwischen, es bleiben genug Nahkaempfer (mindestens 3 und so viele wie Verteidiger).
// Steht der Stapel schon jenseits des Flusses, bleiben Fernkaempfer und Wache, die anderen bilden eine neue Gruppe
static std::map<std::pair<int, int>, int> s_mapPAERangedSplit;

// 7.23 Gruppe nur aus Fernkaempfern und hoechstens 2 Wachen (Speer oder Axt)
static bool PAEIsRangedRest(CvSelectionGroup* pGroup, int& iRanged, int& iOthers)
{
	iRanged = 0;
	iOthers = 0;
	bool bPure = true;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL)
		{
			continue;
		}
		if (PAEIsRangedUnit(pUnit))
		{
			iRanged++;
		}
		else
		{
			iOthers++;
			if (!PAEIsSiegeGuardType(pUnit))
			{
				bPure = false;
			}
		}
	}
	return bPure && iOthers <= 2;
}

bool CvUnitAI::AI_rangedSiegeSplit(CvPlot* pCityPlot)
{
	if (isHuman() || isBarbarian() || plot()->isCity() || !PAETwoStackSiege())
	{
		return false;
	}
	CvSelectionGroup* pGroup = getGroup();
	if (pGroup->getNumUnits() < 4 || !PAESiegeSafe(this, pCityPlot))
	{
		return false;
	}
	PlayerTypes eOwner = getOwnerINLINE();
	int iCityX = pCityPlot->getX_INLINE();
	int iCityY = pCityPlot->getY_INLINE();
	int iTurn = GC.getGameINLINE().getGameTurn();
	std::pair<int, int> key = std::make_pair((int)eOwner, GC.getMapINLINE().plotNumINLINE(iCityX, iCityY));
	std::map<std::pair<int, int>, int>::iterator itSplit = s_mapPAERangedSplit.find(key);
	if (itSplit != s_mapPAERangedSplit.end() && itSplit->second == iTurn)
	{
		return false;
	}

	std::vector<CvUnit*> apRanged;
	std::vector<std::pair<int, CvUnit*> > aGuardCand;
	std::vector<CvUnit*> apRest;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL)
		{
			continue;
		}
		if (PAEIsRangedUnit(pUnit) && PAERangeStrikeUseful(pUnit, plot(), iCityX, iCityY))
		{
			apRanged.push_back(pUnit);
		}
		else
		{
			apRest.push_back(pUnit);
			if (PAEIsSiegeGuardType(pUnit) && pUnit->currHitPoints() * 2 > pUnit->maxHitPoints())
			{
				aGuardCand.push_back(std::make_pair(pUnit->currCombatStr(NULL, NULL), pUnit));
			}
		}
	}
	if ((int)apRanged.size() < 2 || aGuardCand.empty())
	{
		return false;
	}
	int iDefenders = pCityPlot->getNumVisibleEnemyDefenders(this);
	int iGuards = std::min((int)aGuardCand.size(), (iDefenders >= 4) ? 2 : 1);
	std::sort(aGuardCand.begin(), aGuardCand.end(), std::greater<std::pair<int, CvUnit*> >());
	std::vector<CvUnit*> apGuards;
	for (int i = 0; i < iGuards; i++)
	{
		apGuards.push_back(aGuardCand[i].second);
	}
	static UnitCombatTypes eSiege = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SIEGE");
	int iMelee = 0;
	for (int i = 0; i < (int)apRest.size(); i++)
	{
		if (apRest[i]->canAttack() && apRest[i]->getUnitCombatType() != eSiege && std::find(apGuards.begin(), apGuards.end(), apRest[i]) == apGuards.end())
		{
			iMelee++;
		}
	}
	if (iMelee < std::max(3, iDefenders))
	{
		return false;
	}

	bool bHereRiver = PAERiverBetween(plot(), pCityPlot);
	CvPlot* pRiver = NULL;
	CvPlot* pDry = NULL;
	if (bHereRiver)
	{
		// 7.23 nur teilen, wenn die Nahkaempfer eine Seite ohne Fluss erreichen, sonst Teilung jede Runde neu
		// (Aegypten vor Amarna T181/182, Nahkampfstapel bei -1,-1)
		for (int iDir = 0; iDir < NUM_DIRECTION_TYPES && pDry == NULL; iDir++)
		{
			CvPlot* pAdj = plotDirection(iCityX, iCityY, (DirectionTypes)iDir);
			if (pAdj == NULL || atPlot(pAdj) || pAdj->isWater() || pAdj->isPeak() || pAdj->isCity() || !AI_plotValid(pAdj) || pAdj->isVisibleEnemyUnit(this) || PAERiverBetween(pAdj, pCityPlot))
			{
				continue;
			}
			int iPathTurns;
			if (generatePath(pAdj, 0, true, &iPathTurns) && iPathTurns <= 1)
			{
				pDry = pAdj;
			}
		}
		if (pDry == NULL)
		{
			return false;
		}
		// 7.23 es gehen nur Nahkaempfer, alle Fernkaempfer bleiben (sonst holt der Fernstapel sie zurueck, Iberer T301)
		int iGo = 0;
		for (int i = 0; i < (int)apRest.size(); i++)
		{
			if (!PAEIsRangedUnit(apRest[i]) && std::find(apGuards.begin(), apGuards.end(), apRest[i]) == apGuards.end())
			{
				iGo++;
			}
		}
		if (iGo < std::max(3, iDefenders))
		{
			return false;
		}
	}
	else
	{
		int iBestValue = 0;
		for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
		{
			CvPlot* pAdj = plotDirection(iCityX, iCityY, (DirectionTypes)iDir);
			if (pAdj == NULL || atPlot(pAdj) || pAdj->isWater() || pAdj->isPeak() || pAdj->isCity() || !AI_plotValid(pAdj) || pAdj->isVisibleEnemyUnit(this))
			{
				continue;
			}
			if (!PAERiverBetween(pAdj, pCityPlot))
			{
				continue;
			}
			int iPathTurns;
			if (!generatePath(pAdj, 0, true, &iPathTurns) || iPathTurns > 1)
			{
				continue;
			}
			int iValue = 100 + std::max(0, pAdj->defenseModifier(getTeam(), false));
			if (plotDistance(getX_INLINE(), getY_INLINE(), pAdj->getX_INLINE(), pAdj->getY_INLINE()) <= 1)
			{
				iValue += 50;
			}
			// schon ein eigener Fernstapel dort: dazu
			if (pAdj->plotCount(PUF_isPlayer, eOwner) > 0)
			{
				iValue += 200;
			}
			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				pRiver = pAdj;
			}
		}
		if (pRiver == NULL)
		{
			return false;
		}
	}
	s_mapPAERangedSplit[key] = iTurn;
	// verlaesst der Kopf die Gruppe, wuerde der Rest in Einzelteile zerfallen (Endlosrunde Iberer T301)
	bool bWasForceSeparate = pGroup->AI_isForceSeparate();

	CvString szCity = PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString());
	if (bHereRiver)
	{
		// Fernkaempfer und Wache bleiben, die anderen gehen auf eine Seite ohne Fluss
		CvUnit* pNewHead = NULL;
		int iGone = 0;
		for (int i = 0; i < (int)apRest.size(); i++)
		{
			if (PAEIsRangedUnit(apRest[i]) || std::find(apGuards.begin(), apGuards.end(), apRest[i]) != apGuards.end())
			{
				continue;
			}
			iGone++;
			if (pNewHead == NULL)
			{
				apRest[i]->joinGroup(NULL);
				pNewHead = apRest[i];
				if (pNewHead->AI_getUnitAIType() != UNITAI_ATTACK_CITY)
				{
					pNewHead->AI_setUnitAIType(UNITAI_ATTACK_CITY);
				}
			}
			else
			{
				apRest[i]->joinGroup(pNewHead->getGroup());
			}
		}
		if (!bWasForceSeparate && pGroup->getNumUnits() > 0)
		{
			static_cast<CvSelectionGroupAI*>(pGroup)->AI_clearForceSeparate();
		}
		if (pNewHead != NULL)
		{
			if (pNewHead->generatePath(pDry, 0, true))
			{
				pNewHead->getGroup()->pushMission(MISSION_MOVE_TO, pDry->getX_INLINE(), pDry->getY_INLINE());
			}
			else
			{
				pNewHead->getGroup()->pushMission(MISSION_SKIP);
			}
		}
		if (PAE_AI_LOG_ON(1))
		{
			PAEAILog("%s BELAGERUNG %s: Stapel teilt sich, %d Fernkaempfer und %d Wachen bleiben jenseits des Flusses bei %d,%d, %d Nahkaempfer ziehen nach %d,%d ohne Fluss, Verteidiger %d", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(),
				(int)apRanged.size(), iGuards, getX_INLINE(), getY_INLINE(), iGone, pDry->getX_INLINE(), pDry->getY_INLINE(), iDefenders);
		}
		return true;
	}

	// Fernkaempfer und Wache ziehen auf das Flussfeld
	CvUnit* pNewHead = NULL;
	for (int i = 0; i < (int)apRanged.size() + iGuards; i++)
	{
		CvUnit* pUnit = (i < (int)apRanged.size()) ? apRanged[i] : apGuards[i - apRanged.size()];
		if (pNewHead == NULL)
		{
			pUnit->joinGroup(NULL);
			pNewHead = pUnit;
			if (pUnit->AI_getUnitAIType() != UNITAI_ATTACK_CITY)
			{
				pUnit->AI_setUnitAIType(UNITAI_ATTACK_CITY);
			}
		}
		else
		{
			pUnit->joinGroup(pNewHead->getGroup());
		}
	}
	if (!bWasForceSeparate && pGroup->getNumUnits() > 0)
	{
		static_cast<CvSelectionGroupAI*>(pGroup)->AI_clearForceSeparate();
	}
	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s BELAGERUNG %s: Stapel teilt sich, %d Fernkaempfer und %d Wachen ziehen ueber den Fluss nach %d,%d, %d Nahkaempfer bleiben bei %d,%d, Verteidiger %d", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(),
			(int)apRanged.size(), iGuards, pRiver->getX_INLINE(), pRiver->getY_INLINE(), iMelee, getX_INLINE(), getY_INLINE(), iDefenders);
	}
	pNewHead->getGroup()->pushMission(MISSION_MOVE_TO, pRiver->getX_INLINE(), pRiver->getY_INLINE());
	return true;
}

// 7.23 Fernstapel jenseits des Flusses: schiesst jede Runde, stuermt nie selbst. Ohne Nahkampfstapel an der Stadt
// normales Verhalten (Heilen und Rueckzug mit allen). Gefahr oder Wache unter halber Kraft: zum Nahkampfstapel.
// Kein Schuss macht mehr Schaden: zum Nahkampfstapel, bei berechneter Einnahme sofort stuermen.
// Ueberzaehlige Nahkaempfer (Nachschub) gehen zum Nahkampfstapel
bool CvUnitAI::AI_rangedSiegeGroup()
{
	if (isHuman() || isBarbarian() || plot()->isCity() || !PAETwoStackSiege())
	{
		return false;
	}
	CvPlot* pCityPlot = NULL;
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdj = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
		if (pAdj != NULL && pAdj->isCity() && isEnemy(pAdj->getTeam()) && pAdj->getNumVisibleEnemyDefenders(this) > 0 && PAERiverBetween(plot(), pAdj))
		{
			pCityPlot = pAdj;
			break;
		}
	}
	if (pCityPlot == NULL)
	{
		return false;
	}
	CvSelectionGroup* pGroup = getGroup();
	PlayerTypes eOwner = getOwnerINLINE();

	// Reste des Fernstapels auf diesem Feld zusammenfuehren (Abtrennen nach dem Schuss oder Wache als eigene Gruppe,
	// Allobroger T187). 7.23 nur ganze Gruppen aus Fernkaempfern und Wachen, immer die kleinere in die groessere,
	// eine Wache allein tritt dem groessten Rest bei. Aus gemischten Gruppen wird nichts mehr abgezogen, dort
	// nahmen sich zwei Gruppen die Fernkaempfer gegenseitig ab (Endlosrunde Iberer vor Tartessier T301)
	static std::map<int, std::pair<int, int> > s_mapPAERangedGroupCalls;
	int iTurnNow = GC.getGameINLINE().getGameTurn();
	std::pair<int, int>& calls = s_mapPAERangedGroupCalls[GC.getMapINLINE().plotNumINLINE(getX_INLINE(), getY_INLINE())];
	if (calls.first != iTurnNow)
	{
		calls.first = iTurnNow;
		calls.second = 0;
	}
	if (++calls.second > 40)
	{
		// Notbremse gegen Endlosrunde: Zug der Gruppe beenden
		if (calls.second == 41 && PAE_AI_LOG_ON(1))
		{
			PAEAILog("%s BELAGERUNG Fernstapel bei %d,%d: Schleife erkannt, Zug beendet", PAEAILogPlayer(eOwner).c_str(), getX_INLINE(), getY_INLINE());
		}
		for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
		{
			CvUnit* pUnit = ::getUnit(pNode->m_data);
			if (pUnit != NULL)
			{
				pUnit->finishMoves();
			}
		}
		pGroup->pushMission(MISSION_SKIP);
		return true;
	}

	int iOwnRanged = 0;
	int iOwnOthers = 0;
	bool bOwnPure = PAEIsRangedRest(pGroup, iOwnRanged, iOwnOthers);
	bool bLoneGuard = (iOwnRanged == 0 && bOwnPure && PAEIsSiegeGuardType(this));
	// nur ein Fernstapel (nicht mehr als 2 andere oder weniger andere als Fernkaempfer) oder Wachen allein
	if ((iOwnRanged == 0 && !bLoneGuard) || (iOwnRanged > 0 && iOwnOthers > 2 && iOwnOthers > iOwnRanged))
	{
		return false;
	}
	std::vector<CvSelectionGroup*> apMerge;
	CvSelectionGroup* pJoinTarget = NULL;
	int iMergeOthers = iOwnOthers;
	for (CLLNode<IDInfo>* pNode = plot()->headUnitNode(); pNode != NULL; pNode = plot()->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL || pUnit->getOwnerINLINE() != eOwner || pUnit->getDomainType() != DOMAIN_LAND || !pUnit->canFight() || pUnit->getTransportUnit() != NULL || pUnit->getGroup() == pGroup || pUnit->getGroup()->isAutomated())
		{
			continue;
		}
		CvSelectionGroup* pOther = pUnit->getGroup();
		if (pOther == pJoinTarget || std::find(apMerge.begin(), apMerge.end(), pOther) != apMerge.end())
		{
			continue;
		}
		int iR, iO;
		if (!PAEIsRangedRest(pOther, iR, iO))
		{
			continue;
		}
		if (bLoneGuard)
		{
			if (iR > 0 && iO + iOwnOthers <= 2 && (pJoinTarget == NULL || pOther->getNumUnits() > pJoinTarget->getNumUnits()))
			{
				pJoinTarget = pOther;
			}
			continue;
		}
		bool bSmaller = (pOther->getNumUnits() < pGroup->getNumUnits() || (pOther->getNumUnits() == pGroup->getNumUnits() && pOther->getID() > pGroup->getID()));
		if (bSmaller && iMergeOthers + iO <= 2)
		{
			apMerge.push_back(pOther);
			iMergeOthers += iO;
		}
	}
	if (bLoneGuard)
	{
		if (pJoinTarget == NULL)
		{
			return false;
		}
		// Wache geht in den Fernstapel, der wird dadurch wach und handelt selbst
		joinGroup(pJoinTarget);
		return true;
	}
	for (int i = 0; i < (int)apMerge.size(); i++)
	{
		apMerge[i]->mergeIntoGroup(pGroup);
	}
	pGroup = getGroup();

	std::vector<CvUnit*> apRanged;
	std::vector<std::pair<int, CvUnit*> > aOthers;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL)
		{
			continue;
		}
		if (PAEIsRangedUnit(pUnit))
		{
			apRanged.push_back(pUnit);
		}
		else
		{
			aOthers.push_back(std::make_pair((PAEIsSiegeGuardType(pUnit) ? 100000 : 0) + pUnit->currCombatStr(NULL, NULL), pUnit));
		}
	}
	if (apRanged.empty())
	{
		return false;
	}
	CvPlot* pMain = PAEMainSiegePlot(pCityPlot, eOwner, plot());
	if (pMain == NULL)
	{
		// in der Runde der Teilung steht der Nahkampfstapel evtl. noch hier und zieht erst danach weiter
		std::map<std::pair<int, int>, int>::iterator itSplit = s_mapPAERangedSplit.find(std::make_pair((int)eOwner, GC.getMapINLINE().plotNumINLINE(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE())));
		if (itSplit == s_mapPAERangedSplit.end() || itSplit->second != GC.getGameINLINE().getGameTurn())
		{
			return false;
		}
	}
	CvString szCity = PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString());

	// ueberzaehlige Nahkaempfer zum Nahkampfstapel
	int iDefenders = pCityPlot->getNumVisibleEnemyDefenders(this);
	int iGuards = (iDefenders >= 4) ? 2 : 1;
	if (pMain != NULL && (int)aOthers.size() > iGuards)
	{
		std::sort(aOthers.begin(), aOthers.end(), std::greater<std::pair<int, CvUnit*> >());
		CvUnit* pNewHead = NULL;
		for (int i = iGuards; i < (int)aOthers.size(); i++)
		{
			CvUnit* pUnit = aOthers[i].second;
			if (pUnit == this)
			{
				continue;
			}
			if (pNewHead == NULL)
			{
				pUnit->joinGroup(NULL);
				pNewHead = pUnit;
				if (pNewHead->AI_getUnitAIType() != UNITAI_ATTACK_CITY)
				{
					pNewHead->AI_setUnitAIType(UNITAI_ATTACK_CITY);
				}
			}
			else
			{
				pUnit->joinGroup(pNewHead->getGroup());
			}
		}
		if (pNewHead != NULL)
		{
			if (pNewHead->canMove() && pNewHead->generatePath(pMain, 0, true))
			{
				pNewHead->getGroup()->pushMission(MISSION_MOVE_TO, pMain->getX_INLINE(), pMain->getY_INLINE());
			}
			else
			{
				pNewHead->getGroup()->pushMission(MISSION_SKIP);
			}
		}
		pGroup = getGroup();
	}

	// Gefahr oder schwache Wache: zum Nahkampfstapel
	CvUnit* pGuard = plot()->getBestDefender(eOwner);
	bool bDanger = !PAESiegeSafe(this, pCityPlot) || pGuard == NULL || pGuard->currHitPoints() * 2 < pGuard->maxHitPoints();

	// wirkt noch ein Schuss?
	bool bSpent = true;
	for (int i = 0; i < (int)apRanged.size(); i++)
	{
		if (apRanged[i]->getGroup() == pGroup && !PAERangeTargetCapped(apRanged[i], pCityPlot))
		{
			bSpent = false;
			break;
		}
	}

	if (bSpent && !bDanger && PAEisRoundCombat())
	{
		int iCapUsed = 0, iCapDeath = 0;
		if (PAEStackCaptureSim(pGroup, pCityPlot, eOwner, 60, iCapUsed, iCapDeath))
		{
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Fernstapel %d Einheiten, Fernangriff ohne Wirkung, Einnahme berechnet, stuermt ueber den Fluss, noetig %d, Todesrisiko bis %d", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(), pGroup->getNumUnits(), iCapUsed, iCapDeath);
			}
			pGroup->pushMission(MISSION_MOVE_TO, pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE(), MOVE_DIRECT_ATTACK);
			return true;
		}
	}

	if ((bDanger || bSpent) && pMain != NULL)
	{
		if (canMove() && generatePath(pMain, 0, true))
		{
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Fernstapel %d Einheiten bei %d,%d geht zum Nahkampfstapel bei %d,%d, Grund: %s", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(), pGroup->getNumUnits(), getX_INLINE(), getY_INLINE(),
					pMain->getX_INLINE(), pMain->getY_INLINE(), bDanger ? "Gefahr oder Wache unter halber Kraft" : "Fernangriff ohne Wirkung, greift normal an");
			}
			pGroup->pushMission(MISSION_MOVE_TO, pMain->getX_INLINE(), pMain->getY_INLINE());
			return true;
		}
		if (bDanger)
		{
			return false;
		}
	}

	// schiessen
	int iFired = 0;
	for (int i = 0; i < (int)apRanged.size(); i++)
	{
		CvUnit* pUnit = apRanged[i];
		if (pUnit->getGroup() == pGroup && PAERangeStrikeUseful(pUnit, plot(), pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE())
			&& pUnit->rangeStrike(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()))
		{
			iFired++;
		}
	}
	if (iFired > 0)
	{
		GET_PLAYER(eOwner).AI_noteRangedSiege(pCityPlot);
	}
	if (PAE_AI_LOG_ON(2) && PAEAILogOncePerTurn(eOwner, plot(), 9))
	{
		PAEAILog("%s BELAGERUNG %s: Fernstapel %d Einheiten jenseits des Flusses bei %d,%d, %d Schuesse, Nahkampfstapel bei %d,%d", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(), pGroup->getNumUnits(), getX_INLINE(), getY_INLINE(),
			iFired, (pMain != NULL) ? pMain->getX_INLINE() : -1, (pMain != NULL) ? pMain->getY_INLINE() : -1);
	}
	if (pCityPlot->isCity())
	{
		pGroup->pushMission(MISSION_SKIP);
	}
	return true;
}

// 7.23 naechste befreundete Stadt fuer den Rueckzug von einer Belagerung
static CvPlot* PAESiegeRetreatPlot(const CvUnit* pUnit)
{
	CvPlot* pBestRetreatPlot = NULL;
	int iBestPathTurns = MAX_INT;
	for (int iPlayer = 0; iPlayer < MAX_PLAYERS; iPlayer++)
	{
		CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iPlayer);
		if (!kLoopPlayer.isAlive())
		{
			continue;
		}
		int iLoop;
		for (CvCity* pLoopCity = kLoopPlayer.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kLoopPlayer.nextCity(&iLoop))
		{
			CvPlot* pLoopPlot = pLoopCity->plot();
			if (pLoopPlot->isFriendlyCity(*pUnit, false) && !pLoopPlot->isVisibleEnemyUnit(pUnit) && pLoopPlot->area() == pUnit->area())
			{
				int iPathTurns;
				if (pUnit->generatePath(pLoopPlot, 0, true, &iPathTurns) && iPathTurns < iBestPathTurns)
				{
					iBestPathTurns = iPathTurns;
					pBestRetreatPlot = pLoopPlot;
				}
			}
		}
	}
	return pBestRetreatPlot;
}

// 7.23 KI-Log: Kopf der Gruppe mit Typ, KI-Rolle, Feld, Bewegung und Gruppengroesse
static CvString PAESiegeGroupInfo(CvSelectionGroup* pGroup)
{
	CvString szInfo;
	CvUnit* pHead = (pGroup != NULL) ? pGroup->getHeadUnit() : NULL;
	if (pHead == NULL)
	{
		return szInfo;
	}
	szInfo.Format("%s als %s bei %d,%d, Bewegung %d von %d, Gruppe %d", GC.getUnitInfo(pHead->getUnitType()).getType(),
		(pHead->AI_getUnitAIType() != NO_UNITAI) ? GC.getUnitAIInfo(pHead->AI_getUnitAIType()).getType() : "keine",
		pHead->getX_INLINE(), pHead->getY_INLINE(), pHead->movesLeft() / GC.getMOVE_DENOMINATOR(), pHead->maxMoves() / GC.getMOVE_DENOMINATOR(), pGroup->getNumUnits());
	return szInfo;
}

// 7.23 Rueckzug zur befreundeten Stadt: Marschbefehl, danach pruefen, ob die Gruppe wirklich losgezogen ist
// Persien stand T86 bis T183 jede Runde mit 1 Angreifer vor Utier und meldete Rueckzug
static void PAESiegeGoHome(CvSelectionGroup* pGroup, CvPlot* pHome, const CvString& szCity)
{
	CvUnit* pHead = pGroup->getHeadUnit();
	if (pHead == NULL)
	{
		return;
	}
	int iHeadID = pHead->getID();
	PlayerTypes eOwner = pHead->getOwnerINLINE();
	CvPlot* pFrom = pHead->plot();
	bool bCanMove = pGroup->canAllMove();
	pGroup->pushMission(MISSION_MOVE_TO, pHome->getX_INLINE(), pHome->getY_INLINE());
	CvUnit* pAfter = GET_PLAYER(eOwner).getUnit(iHeadID);
	if (pAfter == NULL || !pAfter->atPlot(pFrom) || !PAE_AI_LOG_ON(1))
	{
		return;
	}
	CvSelectionGroup* pAfterGroup = pAfter->getGroup();
	const char* szWhy;
	if (!bCanMove)
	{
		szWhy = "keine Bewegung mehr";
	}
	else if (pAfterGroup->headMissionQueueNode() == NULL)
	{
		szWhy = "Marschbefehl geloescht";
	}
	else
	{
		szWhy = "Marschbefehl wartet, Weg gesperrt";
	}
	PAEAILog("%s BELAGERUNG %s: Rueckzug ausgeblieben, %s, Ziel %s, Grund: %s", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(),
		PAESiegeGroupInfo(pAfterGroup).c_str(), PAEAILogName(pHome->getPlotCity()->getName().GetCString()).c_str(), szWhy);
}

// 7.19.2 Belagerung einer Nachbarstadt durch den ganzen Stack
// Erst bombardieren, dann Fernangriff von Belagerung und Fernkaempfern, Sturm ab PAE_AI_CITY_ATTACK
// Darunter und nichts mehr zu tun: Rueckzug in die naechste befreundete Stadt
// 7.23 Schwelle sinkt mit Ueberzahl, Aufweichen, Stapelangriff, Barbarenzug-Ziel ohne Rueckzug, Log BELAGERUNG
// 7.24 Marschmalus: mindestens die Haelfte der Angreifer muede, dann lohnt eine Runde Rast
static bool PAEGroupMarchTired(CvSelectionGroup* pGroup)
{
	int iTired = 0;
	int iAttackers = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
		if (pLoopUnit != NULL && pLoopUnit->canAttack())
		{
			iAttackers++;
			if (pLoopUnit->marchModifier() < 0)
			{
				iTired++;
			}
		}
	}
	return (iTired > 0 && iTired * 2 >= iAttackers);
}

bool CvUnitAI::AI_siegeCity()
{
	CvPlot* pCityPlot = NULL;
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdjPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
		if (pAdjPlot != NULL && pAdjPlot->isCity() && isEnemy(pAdjPlot->getTeam()) && pAdjPlot->getNumVisibleEnemyDefenders(this) > 0)
		{
			pCityPlot = pAdjPlot;
			break;
		}
	}
	if (pCityPlot == NULL)
	{
		return false;
	}

	// 7.23 Gruppe ohne Angreifer schliesst sich dem eigenen Stapel auf dem Feld an
	// Rammen werden nach dem Beschiessen ohne Bewegung abgetrennt, damit der Sturm nicht ausbleibt
	// Steht der Stapel auf einem anderen Nachbarfeld der Stadt, ziehen sie dorthin und treten naechste Runde bei
	// l37 und l39: Rammen zogen allein heim, waehrend der Hauptstapel die Belagerung hielt
	if (!isHuman() && PAEGroupAttackers(getGroup()) == 0)
	{
		CvSelectionGroup* pBestStack = NULL;
		int iBestStack = 0;
		for (CLLNode<IDInfo>* pNode = plot()->headUnitNode(); pNode != NULL; pNode = plot()->nextUnitNode(pNode))
		{
			CvUnit* pStackUnit = ::getUnit(pNode->m_data);
			if (pStackUnit == NULL || pStackUnit->getOwnerINLINE() != getOwnerINLINE() || pStackUnit->getGroup() == getGroup()
				|| pStackUnit->getDomainType() != DOMAIN_LAND || pStackUnit->isCargo())
			{
				continue;
			}
			int iStack = PAEGroupAttackers(pStackUnit->getGroup());
			if (iStack > iBestStack)
			{
				iBestStack = iStack;
				pBestStack = pStackUnit->getGroup();
			}
		}
		if (pBestStack != NULL)
		{
			if (PAE_AI_LOG_ON(2))
			{
				PAEAILog("%s BELAGERUNG %s: %s ohne Angreifer schliesst sich dem Stapel mit %d Angreifern an", PAEAILogPlayer(getOwnerINLINE()).c_str(),
					PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString()).c_str(), PAESiegeGroupInfo(getGroup()).c_str(), iBestStack);
			}
			getGroup()->mergeIntoGroup(pBestStack);
			return true;
		}

		// Stapel auf den anderen Feldern rund um die Stadt, nur wenn er selbst bleibt und in 2 Runden erreichbar ist
		CvPlot* pBestPlot = NULL;
		int iStackDefenders = pCityPlot->getNumVisibleEnemyDefenders(this);
		for (int iDir = 0; iDir < NUM_DIRECTION_TYPES && getGroup()->canAllMove(); iDir++)
		{
			CvPlot* pStackPlot = plotDirection(pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE(), (DirectionTypes)iDir);
			if (pStackPlot == NULL || atPlot(pStackPlot) || pStackPlot->isWater() || pStackPlot->isVisibleEnemyUnit(this))
			{
				continue;
			}
			int iPlotStack = 0;
			for (CLLNode<IDInfo>* pNode = pStackPlot->headUnitNode(); pNode != NULL; pNode = pStackPlot->nextUnitNode(pNode))
			{
				CvUnit* pStackUnit = ::getUnit(pNode->m_data);
				if (pStackUnit == NULL || pStackUnit->getOwnerINLINE() != getOwnerINLINE()
					|| pStackUnit->getDomainType() != DOMAIN_LAND || pStackUnit->isCargo())
				{
					continue;
				}
				int iStack = PAEGroupAttackers(pStackUnit->getGroup());
				if (iStack > iPlotStack && iStack >= 2 && iStack * 2 >= iStackDefenders
					&& !PAESiegeRetreatBlocks(pStackUnit, pCityPlot->getPlotCity()))
				{
					iPlotStack = iStack;
				}
			}
			int iPathTurns;
			if (iPlotStack > iBestStack && generatePath(pStackPlot, 0, true, &iPathTurns) && iPathTurns <= 2)
			{
				iBestStack = iPlotStack;
				pBestPlot = pStackPlot;
			}
		}
		if (pBestPlot != NULL)
		{
			if (PAE_AI_LOG_ON(2))
			{
				PAEAILog("%s BELAGERUNG %s: %s ohne Angreifer zieht zum Stapel mit %d Angreifern bei %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(),
					PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString()).c_str(), PAESiegeGroupInfo(getGroup()).c_str(), iBestStack,
					pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			}
			CvPlot* pOldPlot = plot();
			CvSelectionGroup* pRamGroup = getGroup();
			pRamGroup->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			// nicht vom Fleck gekommen: Runde beenden, sonst fragt die KI immer wieder nach
			if (pRamGroup->getNumUnits() > 0 && pRamGroup->plot() == pOldPlot && pRamGroup->canAllMove())
			{
				pRamGroup->pushMission(MISSION_SKIP);
			}
			return true;
		}
	}

	// 7.23 zu wenige Angreifer: gar nicht erst belagern, sondern zur naechsten befreundeten Stadt
	// auch wenn sie schiessen koennten, sonst verbraucht der Schuss die Bewegung und der Rueckzug bleibt aus (l26: 65 mal)
	// Ziel des Barbarenzugs ausgenommen, dort regelt der Zug Warten und Nachschub
	// (225 von 298 Rueckzuegen kamen von 1 Angreifer, meist Reste eines beendeten Barbarenzugs)
	{
		CvPlayerAI& kSiegeOwner = GET_PLAYER(getOwnerINLINE());
		bool bCampaignTarget = false;
		if (!isBarbarian() && kSiegeOwner.AI_barbCampaignAreaBlocked(area()) == NULL)
		{
			CvCity* pCampTarget = kSiegeOwner.AI_getBarbCampaignTarget();
			bCampaignTarget = (pCampTarget != NULL && pCampTarget->plot() == pCityPlot && kSiegeOwner.AI_getBarbCampaignStaging() != NULL);
		}
		if (!bCampaignTarget && !isHuman())
		{
			CvSelectionGroup* pWeakGroup = getGroup();
			int iWeakAttackers = 0;
			bool bCanFire = false;
			for (CLLNode<IDInfo>* pNode = pWeakGroup->headUnitNode(); pNode != NULL; pNode = pWeakGroup->nextUnitNode(pNode))
			{
				CvUnit* pWeakUnit = ::getUnit(pNode->m_data);
				if (pWeakUnit == NULL)
				{
					continue;
				}
				if (pWeakUnit->canAttack())
				{
					iWeakAttackers++;
				}
				if ((pWeakUnit->canBombard(plot()) && pWeakUnit->bombardTarget(plot()) != NULL && pWeakUnit->bombardTarget(plot())->plot() == pCityPlot)
					|| PAERangeStrikeUseful(pWeakUnit, plot(), pCityPlot->getX_INLINE(), pCityPlot->getY_INLINE()))
				{
					bCanFire = true;
				}
			}
			int iWeakDefenders = pCityPlot->getNumVisibleEnemyDefenders(this);
			// 7.23 Rueckzug vor dieser Stadt schon beschlossen und Gruppe immer noch zu klein: nicht wieder schiessen, sofort abziehen
			// (l27 Aegypten vor Amarna: jede Runde erst Fernangriff, dann Rueckzug ohne Bewegung, 9 Runden lang)
			if (PAESiegeRetreatBlocks(this, pCityPlot->getPlotCity()))
			{
				CvPlot* pHome = PAESiegeRetreatPlot(this);
				if (pHome != NULL)
				{
					CvString szWeakCity = PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString());
					if (PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(getOwnerINLINE(), pCityPlot, 13))
					{
						PAEAILog("%s BELAGERUNG %s: Rueckzug fortgesetzt, %s geht nach %s, Grund: Rueckzug schon beschlossen, %d Angreifer gegen %d Verteidiger, %s",
							PAEAILogPlayer(getOwnerINLINE()).c_str(), szWeakCity.c_str(), PAESiegeGroupInfo(pWeakGroup).c_str(),
							PAEAILogName(pHome->getPlotCity()->getName().GetCString()).c_str(), iWeakAttackers, iWeakDefenders,
							bCanFire ? "schiesst nicht" : "nichts zu beschiessen");
					}
					PAESiegeGoHome(pWeakGroup, pHome, szWeakCity);
					return true;
				}
			}
			if (iWeakAttackers * 2 < iWeakDefenders)
			{
				CvPlot* pHome = PAESiegeRetreatPlot(this);
				if (pHome != NULL)
				{
					CvString szWeakCity = PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString());
					if (PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(getOwnerINLINE(), pCityPlot, 11))
					{
						PAEAILog("%s BELAGERUNG %s: keine Belagerung, %s geht nach %s, Grund: %d Angreifer gegen %d Verteidiger, %s",
							PAEAILogPlayer(getOwnerINLINE()).c_str(), szWeakCity.c_str(), PAESiegeGroupInfo(pWeakGroup).c_str(),
							PAEAILogName(pHome->getPlotCity()->getName().GetCString()).c_str(), iWeakAttackers, iWeakDefenders,
							bCanFire ? "schiesst nicht, sonst bleibt der Rueckzug aus" : "nichts zu beschiessen");
					}
					PAENoteSiegeRetreat(this, pCityPlot, iWeakAttackers);
					PAESiegeGoHome(pWeakGroup, pHome, szWeakCity);
					return true;
				}
			}
		}
	}

	// 7.23 Fernkaempfer mit Wache auf ein Feld jenseits eines Flusses abteilen
	if (AI_rangedSiegeSplit(pCityPlot))
	{
		return true;
	}
	// 7.23 eigene Fernkaempfer auf anderen Nachbarfeldern schiessen zuerst
	PAEFireRangedNeighbours(pCityPlot, getOwnerINLINE(), getGroup());
	if (!pCityPlot->isCity())
	{
		return true;
	}

	static UnitCombatTypes eSiege = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SIEGE");
	CvSelectionGroup* pGroup = getGroup();
	int iCityX = pCityPlot->getX_INLINE();
	int iCityY = pCityPlot->getY_INLINE();
	bool bAction = false;
	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;

	// 7.23 Sturmversuch ab 3 Runden Fernangriff in Folge. Nach dem Schuss kann keine Einheit mehr angreifen
	// (setMadeAttack), Rom stand so vor Insubrer mit Schaden 0. Kann ein Nahkaempfer stuermen (Todesrisiko bis 40),
	// schiessen alle Fernkaempfer vorher, das erleichtert den Sturm. Sonst bei mehr Fernkaempfern als anderen Soldaten:
	// die schwaechere Haelfte schiesst zuerst, die Staerksten pruefen den Sturm
	bool bStormTry = false;
	int iTryFire = 0; // so viele Fernkaempfer duerfen im Sturmversuch noch schiessen
	int iTryFired = 0;
	std::vector<int> aiTryShooters; // 7.23 IDs der schwaechsten Fernkaempfer, sie schiessen zuerst
	int iFireRounds = GET_PLAYER(getOwnerINLINE()).AI_getRangedSiegeRounds(pCityPlot);
	if (iFireRounds >= 3 && PAEisRoundCombat())
	{
		int iRanged = 0;
		int iOthers = 0;
		bool bMeleeCanStorm = false;
		for (pUnitNode = pGroup->headUnitNode(); pUnitNode != NULL; pUnitNode = pGroup->nextUnitNode(pUnitNode))
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			if (pLoopUnit == NULL || pLoopUnit->getUnitCombatType() == eSiege)
			{
				continue;
			}
			if (PAERangeStrikeUseful(pLoopUnit, plot(), iCityX, iCityY))
			{
				iRanged++;
			}
			else if (pLoopUnit->canAttack())
			{
				iOthers++;
				if (!bMeleeCanStorm && pLoopUnit->canMove() && pLoopUnit->canMoveInto(pCityPlot, true))
				{
					CvUnit* pMeleeDef = pCityPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), pLoopUnit, true);
					if (pMeleeDef != NULL)
					{
						int iKill, iDeath, iDefDmg, iAttDmg;
						PAEpredictCombat(pLoopUnit, pMeleeDef, pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
						bMeleeCanStorm = (iDeath <= 40);
					}
				}
			}
		}
		if (bMeleeCanStorm)
		{
			bStormTry = true;
			iTryFire = iRanged;
		}
		else if (iRanged > iOthers)
		{
			bStormTry = true;
			iTryFire = iRanged / 2;
		}
		if (bStormTry)
		{
			// 7.23 zuerst schiessen die Schwaechsten (hoechstes Todesrisiko, dann wenigste TP), die Staerksten stuermen
			std::vector<std::pair<int, int> > aShooters;
			for (pUnitNode = pGroup->headUnitNode(); pUnitNode != NULL; pUnitNode = pGroup->nextUnitNode(pUnitNode))
			{
				pLoopUnit = ::getUnit(pUnitNode->m_data);
				if (pLoopUnit == NULL || pLoopUnit->getUnitCombatType() == eSiege || !PAERangeStrikeUseful(pLoopUnit, plot(), iCityX, iCityY))
				{
					continue;
				}
				int iWeak = 100000;
				CvUnit* pDef = pCityPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), pLoopUnit, true);
				if (pDef != NULL)
				{
					int iKill, iDeath, iDefDmg, iAttDmg;
					PAEpredictCombat(pLoopUnit, pDef, pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
					iWeak = iDeath * 1000;
				}
				iWeak += pLoopUnit->maxHitPoints() - pLoopUnit->currHitPoints();
				aShooters.push_back(std::make_pair(iWeak, pLoopUnit->getID()));
			}
			std::sort(aShooters.begin(), aShooters.end(), std::greater<std::pair<int, int> >());
			for (int iS = 0; iS < iTryFire && iS < (int)aShooters.size(); iS++)
			{
				aiTryShooters.push_back(aShooters[iS].second);
			}
		}
	}
	bool bRangedFire = false;

	// 7.23 Fernkaempfer ohne Wirkung: alle Ziele an der Schadensgrenze, dann greifen sie normal an
	int iRangedSpent = 0;
	int iRangedUseful = 0;
	for (pUnitNode = pGroup->headUnitNode(); pUnitNode != NULL; pUnitNode = pGroup->nextUnitNode(pUnitNode))
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		if (pLoopUnit == NULL || pLoopUnit->getUnitCombatType() == eSiege || !pLoopUnit->canRangeStrikeAt(plot(), iCityX, iCityY))
		{
			continue;
		}
		if (PAERangeStrikeUseful(pLoopUnit, plot(), iCityX, iCityY))
		{
			iRangedUseful++;
		}
		else
		{
			iRangedSpent++;
		}
	}
	bool bRangedSpent = (iRangedSpent > 0 && iRangedUseful == 0);

	// Bombardieren
	pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);
		if (pLoopUnit->canBombard(plot()) && pLoopUnit->bombardTarget(plot())->plot() == pCityPlot)
		{
			if (pLoopUnit->bombard())
			{
				bAction = true;
			}
		}
	}

	// Fernangriff, zuerst Belagerung dann Fernkaempfer
	for (int iPass = 0; iPass < 2; iPass++)
	{
		pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL)
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			bool bSiegeUnit = (pLoopUnit->getUnitCombatType() == eSiege);
			if (bStormTry && !bSiegeUnit && (iTryFired >= iTryFire || std::find(aiTryShooters.begin(), aiTryShooters.end(), pLoopUnit->getID()) == aiTryShooters.end()))
			{
				continue;
			}
			if ((iPass == 0) == bSiegeUnit && PAERangeStrikeUseful(pLoopUnit, plot(), iCityX, iCityY))
			{
				if (pLoopUnit->rangeStrike(iCityX, iCityY))
				{
					bAction = true;
					if (!bSiegeUnit)
					{
						bRangedFire = true;
						if (bStormTry)
						{
							iTryFired++;
						}
					}
				}
			}
		}
	}

	if (bRangedFire)
	{
		GET_PLAYER(getOwnerINLINE()).AI_noteRangedSiege(pCityPlot);
	}

	if (pGroup->getNumUnits() == 0 || !pCityPlot->isCity())
	{
		return true;
	}

	// 7.23 Einheiten ohne Bewegung nach Bombardieren oder Fernangriff abtrennen: startMission fuehrt
	// den Sturm nur aus, wenn alle Einheiten der Gruppe noch ziehen koennen (canAllMove). Sonst blieb der Sturm
	// jede Runde aus (Greek Poleis: 30 bis 40 Runden Sturm mit Chance 99 ohne Angriff).
	// Kann dieser Kopf selbst nicht mehr ziehen, bilden die beweglichen Einheiten eine neue Gruppe
	if (bAction)
	{
		CvUnit* pNewHead = NULL;
		bool bThisCanMove = canMove();
		pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL)
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			if (pLoopUnit == this)
			{
				continue;
			}
			if (bThisCanMove)
			{
				if (!pLoopUnit->canMove())
				{
					pLoopUnit->joinGroup(NULL);
				}
			}
			else if (pLoopUnit->canMove())
			{
				if (pNewHead == NULL)
				{
					pLoopUnit->joinGroup(NULL);
					pNewHead = pLoopUnit;
				}
				else
				{
					pLoopUnit->joinGroup(pNewHead->getGroup());
				}
			}
		}
		if (!bThisCanMove)
		{
			if (pNewHead == NULL)
			{
				return true;
			}
			pGroup = pNewHead->getGroup();
		}
	}

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvString szCity = PAEAILogName(pCityPlot->getPlotCity()->getName().GetCString());

	// 7.23 Ziel des Barbarenzugs: kein Rueckzug, Warten und Nachschub regelt der Barbarenzug
	bool bCampaign = false;
	if (!isBarbarian() && kOwner.AI_barbCampaignAreaBlocked(area()) == NULL)
	{
		CvCity* pBarbTarget = kOwner.AI_getBarbCampaignTarget();
		bCampaign = (pBarbTarget != NULL && pBarbTarget->plot() == pCityPlot && kOwner.AI_getBarbCampaignStaging() != NULL);
	}

	// Siegchance der staerksten Einheit, die noch angreifen kann
	int iBestOdds = 0;
	int iAttackers = 0;
	pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);
		if (pLoopUnit->canAttack())
		{
			iAttackers++;
			if (pLoopUnit->canMove() && pLoopUnit->canMoveInto(pCityPlot, true))
			{
				iBestOdds = std::max(iBestOdds, pLoopUnit->AI_attackOdds(pCityPlot, true));
			}
		}
	}
	int iDefenders = pCityPlot->getNumVisibleEnemyDefenders(this);

	// 7.23 Sturmschwelle sinkt um 5 je Angreifer mehr als Verteidiger, mindestens 45
	int iThreshold = GC.getDefineINT("PAE_AI_CITY_ATTACK");
	iThreshold = std::max(std::min(iThreshold, 45), iThreshold - 5 * std::max(0, iAttackers - iDefenders));

	// 7.23 PAE-Kampfrunden: Sturm nach erwartetem Schaden des Stapels statt BTS-Siegchance
	bool bPAECombat = PAEisRoundCombat();
	int iExpDamage = 0, iDefHP = 0, iHeal = 0, iUsable = 0, iMaxDeath = 0;
	bool bStorm;
	bool bAllIn = false; // 7.23 Einnahme berechnet: ganzer Stapel stuermt
	int iAllInRisk = 60;
	if (bPAECombat)
	{
		PAEStackAssault(pGroup, pCityPlot, getOwnerINLINE(), iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath);
		bStorm = PAEStackShouldStorm(iExpDamage, iDefHP, iHeal, iMaxDeath, iAttackers, iDefenders);
		int iCapUsed = 0, iCapDeath = 0;
		if (PAEStackCaptureSim(pGroup, pCityPlot, getOwnerINLINE(), iAllInRisk, iCapUsed, iCapDeath))
		{
			bStorm = true;
			bAllIn = true;
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Einnahme berechnet, ganzer Stapel stuermt, noetig %d von %d Angreifern, Todesrisiko bis %d, Verteidiger-TP %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iCapUsed, iAttackers, iCapDeath, iDefHP, iDefenders);
			}
		}
		if (!bStorm && bRangedSpent && iUsable > 0)
		{
			bStorm = true;
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Fernangriff ohne Wirkung, Verteidiger an der Schadensgrenze, %d Fernkaempfer greifen normal an, Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d, Todesrisiko bis %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iRangedSpent, iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath);
			}
		}
		if (!bStorm && bStormTry && iUsable > 0 && iExpDamage > iHeal)
		{
			bStorm = true;
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Sturmversuch nach %d Runden Fernangriff, vorher geschossen %d, Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d, Todesrisiko bis %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iFireRounds, iTryFired, iExpDamage, iDefHP, iHeal, iUsable, iMaxDeath);
			}
		}
	}
	else
	{
		bStorm = (iBestOdds >= iThreshold);
	}

	// 7.24 muede vom Marsch und Sturm nicht sicher: erst eine Runde rasten
	if (bStorm && !bAllIn && !isHuman() && (bPAECombat ? (iMaxDeath >= 20) : (iBestOdds < iThreshold + 15)) && PAEGroupMarchTired(pGroup))
	{
		if (PAE_AI_LOG_ON(1))
		{
			PAEAILog("%s BELAGERUNG %s: Sturm verschoben, Grund: Stapel rastet nach dem Marsch, Angreifer %d, Verteidiger %d, Todesrisiko bis %d, beste Chance %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iAttackers, iDefenders, iMaxDeath, iBestOdds);
		}
		pGroup->pushMission(MISSION_SKIP);
		return true;
	}

	// Sturm, Reihenfolge regelt AI_getBestGroupAttacker
	if (bStorm)
	{
		kOwner.AI_clearRangedSiege(pCityPlot); // 7.23 Fernangriff zaehlt neu
		if (PAE_AI_LOG_ON(1))
		{
			if (bPAECombat)
			{
				PAEAILog("%s BELAGERUNG %s: Sturm, Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d von %d, Todesrisiko bis %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iExpDamage, iDefHP, iHeal, iUsable, iAttackers, iMaxDeath, iDefenders);
			}
			else
			{
				PAEAILog("%s BELAGERUNG %s: Sturm, beste Chance %d, Schwelle %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iBestOdds, iThreshold, iAttackers, iDefenders);
			}
		}
		// 7.23 PAE-Kampfrunden: Einheiten mit mehr als 40 Prozent Todesrisiko gegen einen Verteidiger mit mehr als
		// halber Gesundheit stuermen nicht mit, sie bleiben diese Runde als eigene Gruppe stehen und schliessen sich
		// danach wieder an. Nicht ueber AI_getBestGroupAttacker: dort fuehrte ein Filter zu Endlosrunden (AI_follow)
		if (bPAECombat && pGroup->getNumUnits() > 1)
		{
			CvUnit* pGroupHead = pGroup->getHeadUnit();
			CLLNode<IDInfo>* pRiskNode = pGroup->headUnitNode();
			while (pRiskNode != NULL)
			{
				CvUnit* pRiskUnit = ::getUnit(pRiskNode->m_data);
				pRiskNode = pGroup->nextUnitNode(pRiskNode);
				if (pRiskUnit == NULL || pRiskUnit == pGroupHead || pRiskUnit == this || !pRiskUnit->canAttack() || !pRiskUnit->canMove())
				{
					continue;
				}
				CvUnit* pRiskDef = pCityPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), pRiskUnit, true);
				if (pRiskDef == NULL || (!bAllIn && pRiskDef->currHitPoints() * 2 <= pRiskDef->maxHitPoints()))
				{
					continue;
				}
				int iKill, iDeath, iDefDmg, iAttDmg;
				PAEpredictCombat(pRiskUnit, pRiskDef, pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
				if (iDeath > (bAllIn ? iAllInRisk : 40)) // 7.23 bei berechneter Einnahme bis 60
				{
					pRiskUnit->joinGroup(NULL);
					pRiskUnit->getGroup()->pushMission(MISSION_SKIP);
				}
			}
		}

		// 7.23 Diagnose: Sturm befohlen, aber kein Angriff
		CvPlot* pFromPlot = plot();
		PlayerTypes eOwner = getOwnerINLINE();
		int iOwnBefore = pFromPlot->plotCount(PUF_isPlayer, eOwner);
		int iDefBefore = PAEAttackCountDefenders(pCityPlot, eOwner);
		pGroup->pushMission(MISSION_MOVE_TO, iCityX, iCityY, MOVE_DIRECT_ATTACK);
		if (PAE_AI_LOG_ON(1) && !PAEAttackStarted(pFromPlot, pCityPlot, eOwner, iOwnBefore, iDefBefore))
		{
			PAEAILog("%s ANGRIFF ausgeblieben: Sturm auf %s von %d,%d, %s", PAEAILogPlayer(eOwner).c_str(), szCity.c_str(), pFromPlot->getX_INLINE(), pFromPlot->getY_INLINE(), PAEAttackBlockInfo(pFromPlot, pCityPlot, eOwner).c_str());
		}
		return true;
	}

	// 7.23 Sturmversuch bleibt aus: die uebrigen Fernkaempfer schiessen doch noch
	if (bStormTry)
	{
		pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL)
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			if (pLoopUnit->getUnitCombatType() != eSiege && PAERangeStrikeUseful(pLoopUnit, plot(), iCityX, iCityY) && pLoopUnit->rangeStrike(iCityX, iCityY))
			{
				bAction = true;
				GET_PLAYER(getOwnerINLINE()).AI_noteRangedSiege(pCityPlot);
			}
		}
		if (pGroup->getNumUnits() == 0 || !pCityPlot->isCity())
		{
			return true;
		}
	}

	// 7.23 Aufweichen: Einheit mit Rueckzug oder Kollateralschaden greift allein an,
	// wenn sie mit mindestens 60 Prozent ueberlebt und genug Angreifer folgen; der Kopf des Stapels bleibt stehen
	if (iAttackers >= 2 && iAttackers >= iDefenders)
	{
		CvUnit* pSoftener = NULL;
		int iBestSurvive = 0;
		pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL)
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			if (pLoopUnit != this && (pLoopUnit->withdrawalProbability() > 0 || pLoopUnit->collateralDamage() > 0)
				&& pLoopUnit->canAttack() && pLoopUnit->canMove() && pLoopUnit->canMoveInto(pCityPlot, true))
			{
				int iSurvive = pLoopUnit->AI_attackOdds(pCityPlot, true);
				// 7.23 PAE-Kampfrunden: Ueberleben = 100 minus Todesrisiko gegen den besten Verteidiger
				if (bPAECombat)
				{
					CvUnit* pDef = pCityPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), pLoopUnit, true);
					if (pDef == NULL)
					{
						continue;
					}
					int iKill, iDeath, iDefDmg, iAttDmg;
					PAEpredictCombat(pLoopUnit, pDef, pCityPlot, iKill, iDeath, iDefDmg, iAttDmg);
					iSurvive = 100 - iDeath;
				}
				if (iSurvive >= 60 && iSurvive > iBestSurvive)
				{
					iBestSurvive = iSurvive;
					pSoftener = pLoopUnit;
				}
			}
		}
		if (pSoftener != NULL)
		{
			if (PAE_AI_LOG_ON(1))
			{
				if (bPAECombat)
				{
					PAEAILog("%s BELAGERUNG %s: %s weicht auf, Ueberleben %d, Stapel-Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(),
						GC.getUnitInfo(pSoftener->getUnitType()).getType(), iBestSurvive, iExpDamage, iDefHP, iHeal, iAttackers, iDefenders);
				}
				else
				{
					PAEAILog("%s BELAGERUNG %s: %s weicht auf, Chance mit Rueckzug %d, beste Chance %d, Schwelle %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(),
						GC.getUnitInfo(pSoftener->getUnitType()).getType(), iBestSurvive, iBestOdds, iThreshold, iAttackers, iDefenders);
				}
			}
			pSoftener->joinGroup(NULL);
			pSoftener->getGroup()->pushMission(MISSION_MOVE_TO, iCityX, iCityY, MOVE_DIRECT_ATTACK);
			return true;
		}
	}

	// 7.23 Stapel klar ueberlegen: Angriff nach Stapelstaerke statt Rueckzug (nur mit eigener Gruppe, siehe Abtrennen oben)
	if (pGroup == getGroup() && pGroup->getNumUnits() > 1)
	{
		int iPower = pGroup->AI_compareStacks(pCityPlot, true, true, true);
		if (AI_stackAttackCity(1, 110, true))
		{
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s BELAGERUNG %s: Stapelangriff, Staerke %d, beste Chance %d, Schwelle %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iPower, iBestOdds, iThreshold, iAttackers, iDefenders);
			}
			return true;
		}
	}

	// 7.23 Belagerung einer Stadt eines Volkes halten statt abziehen: ab 3 Angreifern, Stapel sicher, dann warten, Nachschub (CvCityAI)
	// und Umland pluendern; nach 15 Runden ohne Eroberung aufgeben und die Stadt 15 Runden sperren
	CvCity* pTargetCity = pCityPlot->getPlotCity();
	if (!bCampaign && iAttackers >= 3 && pTargetCity != NULL && !pTargetCity->isBarbarian() && GET_TEAM(getTeam()).isAtWar(pTargetCity->getTeam()) && !kOwner.AI_isWarSiegeBlocked(pCityPlot))
	{
		CvUnit* pHeadNow = pGroup->getHeadUnit();
		if (pHeadNow != NULL && PAESiegeSafe(pHeadNow, pCityPlot))
		{
			int iWait = kOwner.AI_noteWarSiege(pCityPlot);
			// 7.23 Halten nur mit Aussicht: mindestens halb so viele Angreifer wie Verteidiger, ab Runde 5 zusaetzlich
			// Schaden ueber der Heilung bzw. brauchbare Chance. Vorher hielt Numidien Cartenna 15 Runden mit 4 gegen 15 Verteidiger,
			// Schaden gleich Heilung
			// 7.23 alle eigenen Angreifer rund um die Stadt zaehlen, nicht nur diese Gruppe (Nachschub soll die Belagerung nicht sperren)
			int iSiegeAttackers = 0;
			for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
			{
				CvPlot* pAdj = plotDirection(iCityX, iCityY, (DirectionTypes)iDir);
				if (pAdj == NULL)
				{
					continue;
				}
				for (CLLNode<IDInfo>* pAdjNode = pAdj->headUnitNode(); pAdjNode != NULL; pAdjNode = pAdj->nextUnitNode(pAdjNode))
				{
					CvUnit* pAdjUnit = ::getUnit(pAdjNode->m_data);
					if (pAdjUnit != NULL && pAdjUnit->getOwnerINLINE() == getOwnerINLINE() && pAdjUnit->canAttack())
					{
						iSiegeAttackers++;
					}
				}
			}
			iSiegeAttackers = std::max(iSiegeAttackers, iAttackers);
			bool bProspect = (iSiegeAttackers * 2 >= iDefenders);
			if (bProspect && iWait >= 5)
			{
				bProspect = bPAECombat ? (iExpDamage > iHeal) : (iBestOdds * 2 >= iThreshold);
			}
			// 7.23 ohne Aussicht erst nach 5 Runden echter Belagerung aufgeben und sperren; davor nur abziehen ohne Sperre
			// (Diadochen: Kleingruppe der Daker mit 3 gegen 7 sperrte in Runde 0 Philippopolis, der Hauptstapel mit 11 zog dann 15 Runden ab)
			if (!bProspect && iWait < 5)
			{
				if (PAE_AI_LOG_ON(1))
				{
					PAEAILog("%s BELAGERUNG %s: Gruppe zu klein, Runde %d, Angreifer %d, an der Stadt %d, Verteidiger %d, Abzug ohne Sperre", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iWait, iAttackers, iSiegeAttackers, iDefenders);
				}
			}
			else if (iWait >= 15 || !bProspect)
			{
				if (PAE_AI_LOG_ON(1))
				{
					PAEAILog("%s BELAGERUNG %s: gibt auf nach %d Runden, %s, Schaden %d, Verteidiger-TP %d, Heilung %d, beste Chance %d, Angreifer %d, Verteidiger %d, 15 Runden gesperrt", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iWait,
						bProspect ? "Zeit um" : "keine Aussicht", iExpDamage, iDefHP, iHeal, iBestOdds, iAttackers, iDefenders);
				}
				kOwner.AI_blockWarSiege(pCityPlot, 15);
			}
			else
			{
				if (pGroup == getGroup() && AI_siegeAvoidRiver(pTargetCity))
				{
					return true;
				}
				if (iWait >= 2)
				{
					AI_siegePillage(pGroup, pCityPlot);
				}
				if (PAE_AI_LOG_ON((iWait % 5 == 0) ? 1 : 2) && PAEAILogOncePerTurn(getOwnerINLINE(), pCityPlot, 1))
				{
					PAEAILog("%s BELAGERUNG %s: haelt Belagerung, Runde %d, Schaden %d, Verteidiger-TP %d, Heilung %d, beste Chance %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iWait, iExpDamage, iDefHP, iHeal, iBestOdds, iAttackers, iDefenders);
				}
				pGroup->pushMission(MISSION_SKIP);
				return true;
			}
		}
		else if (PAE_AI_LOG_ON(1))
		{
			PAEAILog("%s BELAGERUNG %s: unsicher, staerkere Feinde in der Naehe", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str());
		}
	}

	// Noch zu stark, Rest wartet
	// 7.23 nur mit Aussicht: mindestens halb so viele Angreifer wie Verteidiger und Schaden ueber der Heilung bzw. brauchbare Chance,
	// sonst Rueckzug (vorher wartete z. B. 1 Angreifer gegen 4 Verteidiger 20 Runden vor der Stadt)
	bool bWorthWaiting = (iAttackers * 2 >= iDefenders) && (bPAECombat ? (iExpDamage > 0 && iExpDamage - iHeal > 0) : (iBestOdds * 2 >= iThreshold));
	if (bAction && !bCampaign && bWorthWaiting)
	{
		if (PAE_AI_LOG_ON(2))
		{
			PAEAILog("%s BELAGERUNG %s: wartet nach Fernangriff, beste Chance %d, Schaden %d, Heilung %d, Angreifer %d, Verteidiger %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iBestOdds, iExpDamage, iHeal, iAttackers, iDefenders);
		}
		pGroup->pushMission(MISSION_SKIP);
		return true;
	}

	if (bCampaign)
	{
		if (PAE_AI_LOG_ON(2) && PAEAILogOncePerTurn(getOwnerINLINE(), pCityPlot, 2))
		{
			if (bPAECombat)
			{
				PAEAILog("%s BELAGERUNG %s: zu schwach, Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d, Verteidiger %d, weiter mit Barbarenzug", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iExpDamage, iDefHP, iHeal, iAttackers, iDefenders);
			}
			else
			{
				PAEAILog("%s BELAGERUNG %s: zu schwach, beste Chance %d, Schwelle %d, weiter mit Barbarenzug", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(), iBestOdds, iThreshold);
			}
		}
		return false;
	}

	// Nichts mehr zu bombardieren oder zu beschiessen und zu schwach: in die naechste befreundete Stadt abziehen, heilen und sammeln
	CvPlot* pBestRetreatPlot = PAESiegeRetreatPlot(this);
	if (pBestRetreatPlot != NULL)
	{
		if (PAE_AI_LOG_ON(1))
		{
			CvString szWho = PAESiegeGroupInfo(pGroup); // 7.23 wer zieht ab
			if (bPAECombat)
			{
				PAEAILog("%s BELAGERUNG %s: Rueckzug nach %s, Schaden %d, Verteidiger-TP %d, Heilung %d, Angreifer %d, Verteidiger %d, %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(),
					PAEAILogName(pBestRetreatPlot->getPlotCity()->getName().GetCString()).c_str(), iExpDamage, iDefHP, iHeal, iAttackers, iDefenders, szWho.c_str());
			}
			else
			{
				PAEAILog("%s BELAGERUNG %s: Rueckzug nach %s, beste Chance %d, Schwelle %d, Angreifer %d, Verteidiger %d, %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), szCity.c_str(),
					PAEAILogName(pBestRetreatPlot->getPlotCity()->getName().GetCString()).c_str(), iBestOdds, iThreshold, iAttackers, iDefenders, szWho.c_str());
			}
		}
		PAENoteSiegeRetreat(this, pCityPlot, iAttackers); // 7.23
		PAESiegeGoHome(pGroup, pBestRetreatPlot, szCity); // 7.23 meldet, wenn die Gruppe stehen bleibt
		return true;
	}

	return false;
}


// 7.23 Angriffsstapel reagiert auf neue Lage statt stur weiter zu belagern
// 1. Rueckeroberung: eigene Stadt vor hoechstens 10 Runden verloren, nah und schwach verteidigt
// 2. Bedrohte eigene Stadt: Feind im Umkreis 2 staerker als die Besatzung, Hilfe nur so viel wie fehlt
// Kein Abbruch, wenn der Sturm auf die belagerte Stadt unmittelbar bevorsteht
bool CvUnitAI::AI_reactToThreat()
{
	PROFILE_FUNC();

	if (isBarbarian() || getDomainType() != DOMAIN_LAND)
	{
		return false;
	}

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvTeamAI& kTeam = GET_TEAM(getTeam());
	if (kTeam.getAtWarCount(true) == 0)
	{
		return false;
	}

	const int iMaxTurns = 4;
	const int iMaxDist = 8;
	const int iLostTurns = 10;
	const int iFarTurns = 15; // 7.24 grosser Stapel schickt einen Teil auch weit heim
	CvSelectionGroup* pGroup = getGroup();
	int iOurStr = pGroup->AI_sumStrength(NULL, DOMAIN_LAND);
	if (iOurStr <= 0)
	{
		return false;
	}
	const bool bBigStack = (pGroup->getNumUnits() >= 6);
	bool bBestFar = false;

	// Belagerte Nachbarstadt, Sturm steht bevor: dabei bleiben
	CvPlot* pSiegePlot = NULL;
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdjPlot = plotDirection(getX_INLINE(), getY_INLINE(), (DirectionTypes)iDir);
		if (pAdjPlot != NULL && pAdjPlot->isCity() && isEnemy(pAdjPlot->getTeam()) && pAdjPlot->getNumVisibleEnemyDefenders(this) > 0)
		{
			pSiegePlot = pAdjPlot;
			break;
		}
	}
	if (pSiegePlot != NULL && pGroup->AI_attackOdds(pSiegePlot, true) >= GC.getDefineINT("PAE_AI_CITY_ATTACK"))
	{
		return false;
	}

	CvCity* pBestLost = NULL;
	CvCity* pBestThreat = NULL;
	int iBestValue = 0;
	int iBestNeeded = 0;
	int iPathTurns;
	int iLoop;

	// 1. Rueckeroberung
	if (pGroup->getNumUnits() >= 2)
	{
		for (int iPlayer = 0; iPlayer < MAX_CIV_PLAYERS; iPlayer++)
		{
			CvPlayer& kEnemy = GET_PLAYER((PlayerTypes)iPlayer);
			if (!kEnemy.isAlive() || !kTeam.isAtWar(kEnemy.getTeam()))
			{
				continue;
			}
			for (CvCity* pLoopCity = kEnemy.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kEnemy.nextCity(&iLoop))
			{
				if (pLoopCity->area() != area() || pLoopCity->getPreviousOwner() == NO_PLAYER || GET_PLAYER(pLoopCity->getPreviousOwner()).getTeam() != getTeam())
				{
					continue;
				}
				if (GC.getGameINLINE().getGameTurn() - pLoopCity->getGameTurnAcquired() > iLostTurns)
				{
					continue;
				}
				if (plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()) > iMaxDist)
				{
					continue;
				}
				// schon daneben: normale Belagerung uebernimmt
				if (pSiegePlot == pLoopCity->plot())
				{
					return false;
				}
				int iDef = pLoopCity->plot()->AI_sumStrength(NO_PLAYER, getOwnerINLINE(), DOMAIN_LAND, true, true, false);
				if (iOurStr * 100 < iDef * 130)
				{
					continue;
				}
				if (!generatePath(pLoopCity->plot(), 0, true, &iPathTurns) || iPathTurns > iMaxTurns)
				{
					continue;
				}
				int iValue = ((pLoopCity->getPopulation() + 5) * 150) / (iPathTurns + 1);
				if (pLoopCity->isCapital() || pLoopCity->getOriginalOwner() == getOwnerINLINE())
				{
					iValue *= 2;
				}
				if (iValue > iBestValue)
				{
					iBestValue = iValue;
					pBestLost = pLoopCity;
					pBestThreat = NULL;
				}
			}
		}
	}

	// 2. Bedrohte eigene Stadt
	for (CvCity* pLoopCity = kOwner.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kOwner.nextCity(&iLoop))
	{
		CvPlot* pCityPlot = pLoopCity->plot();
		if (pLoopCity->area() != area() || pCityPlot->isVisibleEnemyUnit(this))
		{
			continue;
		}
		// 7.24 weiter weg nur grosse Stapel, die dann nur einen Teil schicken
		bool bFar = (plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()) > iMaxDist);
		if (bFar && !bBigStack)
		{
			continue;
		}
		int iEnemy = kOwner.AI_getEnemyPlotStrength(pCityPlot, 2, false, false);
		if (iEnemy <= 0)
		{
			continue;
		}
		int iDef = pCityPlot->AI_sumStrength(getOwnerINLINE(), NO_PLAYER, DOMAIN_LAND, true, false, false);
		bool bHere = atPlot(pCityPlot);
		if (bHere)
		{
			// schon da: bleiben, solange die uebrige Besatzung nicht reicht
			iDef = std::max(0, iDef - pGroup->AI_sumStrength(pCityPlot, DOMAIN_LAND));
			if (iEnemy * 100 <= iDef * 110)
			{
				continue;
			}
		}
		else
		{
			// Verstaerkung schon unterwegs mitzaehlen
			int iGroupLoop;
			for (CvSelectionGroup* pLoopGroup = kOwner.firstSelectionGroup(&iGroupLoop); pLoopGroup != NULL; pLoopGroup = kOwner.nextSelectionGroup(&iGroupLoop))
			{
				if (pLoopGroup != pGroup && pLoopGroup->AI_getMissionAIType() == MISSIONAI_GUARD_CITY && pLoopGroup->AI_getMissionAIPlot() == pCityPlot && pLoopGroup->plot() != pCityPlot)
				{
					iDef += pLoopGroup->AI_sumStrength(pCityPlot, DOMAIN_LAND);
				}
			}
			if (iEnemy * 100 <= iDef * 130)
			{
				continue;
			}
		}
		if (!bHere && (!generatePath(pCityPlot, 0, true, &iPathTurns) || iPathTurns > (bBigStack ? iFarTurns : iMaxTurns)))
		{
			continue;
		}
		if (bHere)
		{
			iPathTurns = 0;
			bFar = false;
		}
		else if (iPathTurns > iMaxTurns)
		{
			bFar = true;
		}
		int iValue = ((pLoopCity->getPopulation() + 5) * 100) / (iPathTurns + 1);
		if (pLoopCity->isCapital())
		{
			iValue *= 2;
		}
		if (bFar)
		{
			iValue /= 2; // 7.24 nahe Staedte zuerst
		}
		if (iValue > iBestValue)
		{
			iBestValue = iValue;
			pBestThreat = pLoopCity;
			bBestFar = bFar;
			pBestLost = NULL;
			iBestNeeded = (iEnemy * 130) / 100 - iDef;
		}
	}

	if (pBestLost != NULL)
	{
		if (AI_goToTargetCity(pBestLost, 0))
		{
			// Stufe 1 nur beim Abbruch einer Belagerung, sonst jede Runde Stufe 2
			if (PAE_AI_LOG_ON(pSiegePlot != NULL ? 1 : 2))
			{
				PAEAILog("%s STAPEL %d Einheiten bei %d,%d: RUECKEROBERUNG Stadt bei %d,%d von %s", PAEAILogPlayer(getOwnerINLINE()).c_str(), pGroup->getNumUnits(), getX_INLINE(), getY_INLINE(), pBestLost->getX_INLINE(), pBestLost->getY_INLINE(), PAEAILogPlayer(pBestLost->getOwnerINLINE()).c_str());
			}
			return true;
		}
		return false;
	}

	if (pBestThreat == NULL)
	{
		return false;
	}

	CvPlot* pTargetPlot = pBestThreat->plot();
	if (atPlot(pTargetPlot))
	{
		if (AI_anyAttack(1, 65))
		{
			return true;
		}
		pGroup->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, pTargetPlot);
		return true;
	}

	int iNumUnits = pGroup->getNumUnits();

	// 7.24 Stapel aufteilen statt ganz oder gar nicht: Heimat weit weg bedroht oder Stapel steht in der Stadt
	// eines Verbuendeten bzw. Vasallen. Dort bleibt, was die Stadt braucht, der Rest zieht heim
	// Fall Libyer: 38 Einheiten bewachten die Gotenhauptstadt, das eigene Kernland fiel
	int iLocalNeed = 0;
	const bool bFriendCity = (plot()->isCity() && plot()->getOwnerINLINE() != getOwnerINLINE());
	if (bFriendCity)
	{
		int iLocalEnemy = kOwner.AI_getEnemyPlotStrength(plot(), 2, false, false);
		int iLocalDef = plot()->AI_sumStrength(plot()->getOwnerINLINE(), NO_PLAYER, DOMAIN_LAND, true, false, false);
		iLocalNeed = std::max(0, (iLocalEnemy * 130) / 100 - iLocalDef);
	}
	if (bBestFar || iLocalNeed > 0)
	{
		// weit weg mindestens die Haelfte behalten, ausser in der befreundeten Stadt
		int iKeep = bFriendCity ? iLocalNeed : std::max(iLocalNeed, iOurStr / 2);
		std::vector<CvUnit*> aHome;
		int iSent = 0;
		CLLNode<IDInfo>* pHomeNode = pGroup->headUnitNode();
		while (pHomeNode != NULL && iSent < iBestNeeded)
		{
			CvUnit* pLoopUnit = ::getUnit(pHomeNode->m_data);
			pHomeNode = pGroup->nextUnitNode(pHomeNode);
			// Rammboecke und Heiler bleiben beim Stapel
			if (pLoopUnit == NULL || pLoopUnit == this || !pLoopUnit->canDefend() || !pLoopUnit->canMove()
				|| pLoopUnit->getDomainType() != DOMAIN_LAND || !pLoopUnit->isMilitaryHappiness())
			{
				continue;
			}
			int iStr = pLoopUnit->currEffectiveStr(NULL, NULL);
			if (iOurStr - iSent - iStr < iKeep)
			{
				continue;
			}
			aHome.push_back(pLoopUnit);
			iSent += iStr;
		}
		// Einzelne Einheiten nur, wenn sie reichen, sonst sterben sie unterwegs
		if (!aHome.empty() && (iSent >= iBestNeeded || aHome.size() >= 3) && (int)aHome.size() < iNumUnits)
		{
			CvUnit* pHomeHead = aHome[0];
			pHomeHead->joinGroup(NULL);
			for (uint i = 1; i < aHome.size(); i++)
			{
				aHome[i]->joinGroup(pHomeHead->getGroup());
			}
			int iHomeTurns = 0;
			pHomeHead->generatePath(pTargetPlot, 0, true, &iHomeTurns);
			pHomeHead->getGroup()->pushMission(MISSION_MOVE_TO, pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pTargetPlot);
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s STAPEL %d Einheiten bei %d,%d: TEILUNG %d Einheiten zur bedrohten Stadt %s bei %d,%d, %d Runden, Grund: %s, Staerke geschickt %d von noetig %d, bleiben %d mit Staerke %d, behalten mindestens %d", PAEAILogPlayer(getOwnerINLINE()).c_str(),
					iNumUnits, getX_INLINE(), getY_INLINE(), (int)aHome.size(), PAEAILogName(pBestThreat->getName().GetCString()).c_str(), pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), iHomeTurns,
					bFriendCity ? "steht in Stadt eines Verbuendeten" : "eigene Stadt weit weg bedroht", iSent, iBestNeeded, iNumUnits - (int)aHome.size(), iOurStr - iSent, iKeep);
			}
			// Rest macht normal weiter
			return false;
		}
		// weit weg zieht nie der ganze Stapel
		if (bBestFar)
		{
			if (PAE_AI_LOG_ON(2))
			{
				PAEAILog("%s STAPEL %d Einheiten bei %d,%d: keine TEILUNG fuer bedrohte Stadt %s bei %d,%d, noetig %d, Staerke %d, behalten mindestens %d", PAEAILogPlayer(getOwnerINLINE()).c_str(),
					iNumUnits, getX_INLINE(), getY_INLINE(), PAEAILogName(pBestThreat->getName().GetCString()).c_str(), pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), iBestNeeded, iOurStr, iKeep);
			}
			return false;
		}
	}

	// Teil abstellen, wenn der Stapel deutlich mehr hat als fehlt
	if (iNumUnits >= 4 && iBestNeeded * 3 < iOurStr * 2)
	{
		std::vector<CvUnit*> aDetach;
		int iSent = 0;
		CLLNode<IDInfo>* pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL && iSent < iBestNeeded)
		{
			CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			if (pLoopUnit != NULL && pLoopUnit != this && pLoopUnit->canDefend() && pLoopUnit->canMove() && pLoopUnit->getDomainType() == DOMAIN_LAND)
			{
				aDetach.push_back(pLoopUnit);
				iSent += pLoopUnit->currEffectiveStr(pTargetPlot, NULL);
			}
		}
		if (iSent >= iBestNeeded && (int)aDetach.size() < iNumUnits - 1)
		{
			for (uint i = 0; i < aDetach.size(); i++)
			{
				aDetach[i]->joinGroup(NULL);
				aDetach[i]->getGroup()->pushMission(MISSION_MOVE_TO, pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pTargetPlot);
			}
			if (PAE_AI_LOG_ON(1))
			{
				PAEAILog("%s STAPEL %d Einheiten bei %d,%d: %d Einheiten zur bedrohten Stadt bei %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), iNumUnits, getX_INLINE(), getY_INLINE(), (int)aDetach.size(), pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE());
			}
			// Rest macht normal weiter
			return false;
		}
	}

	bool bNewTarget = (pGroup->AI_getMissionAIPlot() != pTargetPlot);
	pGroup->pushMission(MISSION_MOVE_TO, pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pTargetPlot);
	if (PAE_AI_LOG_ON(bNewTarget ? 1 : 2))
	{
		PAEAILog("%s STAPEL %d Einheiten bei %d,%d: ganz zur bedrohten Stadt bei %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), iNumUnits, getX_INLINE(), getY_INLINE(), pTargetPlot->getX_INLINE(), pTargetPlot->getY_INLINE());
	}
	return true;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_cityAttack(int iRange, int iOddsThreshold, bool bFollow)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	FAssert(canMove());

	if (bFollow)
	{
		iSearchRange = 1;
	}
	else
	{
		iSearchRange = AI_searchRange(iRange);
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot->isCity() || (pLoopPlot->isCity(true, getTeam()) && pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (AI_potentialEnemy(pLoopPlot->getTeam(), pLoopPlot))
						{
							if (!atPlot(pLoopPlot) && ((bFollow) ? canMoveInto(pLoopPlot, true) : (generatePath(pLoopPlot, 0, true, &iPathTurns) && (iPathTurns <= iRange))))
							{
								iValue = getGroup()->AI_attackOdds(pLoopPlot, true);

								if (iValue >= AI_finalOddsThreshold(pLoopPlot, iOddsThreshold))
								{
									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = ((bFollow) ? pLoopPlot : getPathEndTurnPlot());
										FAssert(!atPlot(pBestPlot));
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), ((bFollow) ? MOVE_DIRECT_ATTACK : 0));
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_anyAttack(int iRange, int iOddsThreshold, int iMinStack, bool bFollow)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	FAssert(canMove());

	if (AI_rangeAttack(iRange))
	{
		return true;
	}

	if (bFollow)
	{
		iSearchRange = 1;
	}
	else
	{
		iSearchRange = AI_searchRange(iRange);
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot->isVisibleEnemyUnit(this) || (pLoopPlot->isCity() && AI_potentialEnemy(pLoopPlot->getTeam())))
					{
						if (!atPlot(pLoopPlot) && ((bFollow) ? canMoveInto(pLoopPlot, true) : (generatePath(pLoopPlot, 0, true, &iPathTurns) && (iPathTurns <= iRange))))
						{
							if (pLoopPlot->getNumVisibleEnemyDefenders(this) >= iMinStack && !AI_isBaitPlot(pLoopPlot)) // 7.24 kein Koeder
							{
								iValue = getGroup()->AI_attackOdds(pLoopPlot, true);

								if (iValue >= AI_finalOddsThreshold(pLoopPlot, iOddsThreshold))
								{
									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = ((bFollow) ? pLoopPlot : getPathEndTurnPlot());
										FAssert(!atPlot(pBestPlot));
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), ((bFollow) ? MOVE_DIRECT_ATTACK : 0));
		return true;
	}

	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_rangeAttack(int iRange)
{
	PROFILE_FUNC();

	FAssert(canMove());

	if (!canRangeStrike())
	{
		return false;
	}

	int iSearchRange = AI_searchRange(iRange);

	int iBestValue = 101; // BTS: 0, PAE: hit the strongest enemy from the distance, not the weakest!
	CvPlot* pBestPlot = NULL;

	for (int iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (int iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				// PAE 7.13
				if (!pLoopPlot->isPeak())
				{
					if (pLoopPlot->isVisibleEnemyUnit(this) || (pLoopPlot->isCity() && AI_potentialEnemy(pLoopPlot->getTeam())))
					{
						if (!atPlot(pLoopPlot) && PAERangeStrikeUseful(this, plot(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE())) // 7.23 nur mit Wirkung
						{
							int iValue = getGroup()->AI_attackOdds(pLoopPlot, true);

							 // BTS: iValue > iBestValue, PAE: hit the strongest enemy from the distance, not the weakest!
							if (iValue < iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_RANGE_ATTACK, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0);
		return true;
	}

	return false;
}

bool CvUnitAI::AI_leaveAttack(int iRange, int iOddsThreshold, int iStrengthThreshold)
{
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvCity* pCity;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	FAssert(canMove());

	iSearchRange = iRange;

	iBestValue = 0;
	pBestPlot = NULL;

	pCity = plot()->getPlotCity();

	if ((pCity != NULL) && (pCity->getOwnerINLINE() == getOwnerINLINE()))
	{
		int iOurStrength = GET_PLAYER(getOwnerINLINE()).AI_getOurPlotStrength(plot(), 0, false, false);
		int iEnemyStrength = GET_PLAYER(getOwnerINLINE()).AI_getEnemyPlotStrength(plot(), 2, false, false);
		if (iEnemyStrength > 0)
		{
			if (((iOurStrength * 100) / iEnemyStrength) < iStrengthThreshold)
			{
				return false;
			}
			if (plot()->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE()) <= getGroup()->getNumUnits())
			{
				return false;
			}
		}
	}

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot->isVisibleEnemyUnit(this) || (pLoopPlot->isCity() && AI_potentialEnemy(pLoopPlot->getTeam(), pLoopPlot)))
					{
						if (!atPlot(pLoopPlot) && (generatePath(pLoopPlot, 0, true, &iPathTurns) && (iPathTurns <= iRange)))
						{
							if (pLoopPlot->getNumVisibleEnemyDefenders(this) > 0 && !AI_isBaitPlot(pLoopPlot)) // 7.24 kein Koeder
							{
								iValue = getGroup()->AI_attackOdds(pLoopPlot, true);

								if (iValue >= AI_finalOddsThreshold(pLoopPlot, iOddsThreshold))
								{
									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										FAssert(!atPlot(pBestPlot));
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0);
		return true;
	}

	return false;

}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_blockade()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestBlockadePlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestBlockadePlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (potentialWarAction(pLoopPlot))
			{
				pCity = pLoopPlot->getWorkingCity();

				if (pCity != NULL)
				{
					if (pCity->isCoastal(GC.getMIN_WATER_SIZE_FOR_OCEAN()))
					{
						if (!(pCity->isBarbarian()))
						{
							FAssert(isEnemy(pCity->getTeam()) || GET_TEAM(getTeam()).AI_getWarPlan(pCity->getTeam()) != NO_WARPLAN);

							if (!(pLoopPlot->isVisibleEnemyUnit(this)) && canPlunder(pLoopPlot))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BLOCKADE, getGroup(), 2) == 0)
								{
									if (generatePath(pLoopPlot, 0, true, &iPathTurns))
									{
										iValue = 1;

										iValue += std::min(pCity->getPopulation(), pCity->countNumWaterPlots());

										iValue += GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pCity->plot());

										iValue += (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCity->plot(), MISSIONAI_ASSAULT, getGroup(), 2) * 3);

										if (canBombard(pLoopPlot))
										{
											iValue *= 2;
										}

										iValue *= 1000;

										iValue /= (iPathTurns + 1);
										
										if (iPathTurns == 1)
										{
											//Prefer to have movement remaining to Bombard + Plunder
											iValue *= 1 + std::min(2, getPathLastNode()->m_iData1);
										}

										// if not at war with this plot owner, then devalue plot if we already inside this owner's borders
										// (because declaring war will pop us some unknown distance away)
										if (!isEnemy(pLoopPlot->getTeam()) && plot()->getTeam() == pLoopPlot->getTeam())
										{
											iValue /= 10;
										}

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = getPathEndTurnPlot();
											pBestBlockadePlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestBlockadePlot != NULL))
	{
		FAssert(canPlunder(pBestBlockadePlot));
		if (atPlot(pBestBlockadePlot) && !isEnemy(pBestBlockadePlot->getTeam(), pBestBlockadePlot))
		{
			getGroup()->groupDeclareWar(pBestBlockadePlot, true);
		}
		
		if (atPlot(pBestBlockadePlot))
		{
			if (canBombard(plot()))
			{
				getGroup()->pushMission(MISSION_BOMBARD, -1, -1, 0, false, false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
			}

			getGroup()->pushMission(MISSION_PLUNDER, -1, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
			
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_pirateBlockade()
{
	PROFILE_FUNC();
	
	int iPathTurns;
	int iValue;
	int iI;
	
	std::vector<int> aiDeathZone(GC.getMapINLINE().numPlotsINLINE(), 0);
	
	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);
		if (AI_plotValid(pLoopPlot) || (pLoopPlot->isCity() && pLoopPlot->isAdjacentToArea(area())))
		{
			if (pLoopPlot->isOwned() && (pLoopPlot->getTeam() != getTeam()))
			{
				int iBestHostileMoves = 0;
				CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
				while (pUnitNode != NULL)
				{
					CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
					pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
					if (isEnemy(pLoopUnit->getTeam(), pLoopUnit->plot()))
					{
						if (pLoopUnit->getDomainType() == DOMAIN_SEA && !pLoopUnit->isInvisible(getTeam(), false))
						{
							if (pLoopUnit->canAttack())
							{
								if (pLoopUnit->currEffectiveStr(NULL, NULL, NULL) > currEffectiveStr(pLoopPlot, pLoopUnit, NULL))
								{
									iBestHostileMoves = std::max(iBestHostileMoves, pLoopUnit->getMoves());									
								}
							}
						}
					}
				}
				if (iBestHostileMoves > 0)
				{
					for (int iX = -iBestHostileMoves; iX <= iBestHostileMoves; iX++)
					{
						for (int iY = -iBestHostileMoves; iY <= iBestHostileMoves; iY++)
						{
							CvPlot * pRangePlot = plotXY(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), iX, iY);
							if (pRangePlot != NULL)
							{
								aiDeathZone[GC.getMap().plotNumINLINE(pRangePlot->getX_INLINE(), pRangePlot->getY_INLINE())]++;
							}
						}
					}
				}
			}
		}
	}
	
	bool bIsInDanger = aiDeathZone[GC.getMap().plotNumINLINE(getX_INLINE(), getY_INLINE())] > 0;
	
	if (!bIsInDanger)
	{
		if (getDamage() > 0)
		{
			if (!plot()->isOwned() && !plot()->isAdjacentOwned())
			{
				if (AI_retreatToCity(false, false, 1 + getDamage() / 20))
				{
					return true;
				}
				getGroup()->pushMission(MISSION_SKIP);
				return true;
			}
		}
	}
	
	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestBlockadePlot = NULL;
	bool bBestIsForceMove = false;
	bool bBestIsMove = false;
	
	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (!(pLoopPlot->isVisibleEnemyUnit(this)) && canPlunder(pLoopPlot))
			{
				if (GC.getGame().getSorenRandNum(4, "AI Pirate Blockade") == 0)
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BLOCKADE, getGroup(), 3) == 0)
					{
						if (generatePath(pLoopPlot, 0, true, &iPathTurns))
						{
							int iBlockadedCount = 0;
							int iPopulationValue = 0;
							int iRange = GC.getDefineINT("SHIP_BLOCKADE_RANGE") - 1;
							for (int iX = -iRange; iX <= iRange; iX++)
							{
								for (int iY = -iRange; iY <= iRange; iY++)
								{
									CvPlot* pRangePlot = plotXY(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), iX, iY);
									if (pRangePlot != NULL)
									{
										bool bPlotBlockaded = false;
										if (pRangePlot->isWater() && pRangePlot->isOwned() && isEnemy(pRangePlot->getTeam(), pLoopPlot))
										{
											bPlotBlockaded = true;
											iBlockadedCount += pRangePlot->getBlockadedCount(pRangePlot->getTeam());
										}
										
										if (!bPlotBlockaded)
										{
											CvCity* pPlotCity = pRangePlot->getPlotCity();
											if (pPlotCity != NULL)
											{
												if (isEnemy(pPlotCity->getTeam(), pLoopPlot))															
												{
													int iCityValue = 3 + pPlotCity->getPopulation();
													iCityValue *= (atWar(getTeam(), pPlotCity->getTeam()) ? 1 : 3);
													if (GET_PLAYER(pPlotCity->getOwnerINLINE()).isNoForeignTrade())
													{
														iCityValue /= 2;
													}
													iPopulationValue += iCityValue;
													
												}
											}
										}
									}
								}
							}
							iValue = iPopulationValue;
							
							iValue *= 1000;
							
							iValue /= 16 + iBlockadedCount;
							
							bool bMove = ((getPathLastNode()->m_iData2 == 1) && getPathLastNode()->m_iData1 > 0);
							if (atPlot(pLoopPlot))
							{
								iValue *= 3;
							}
							else if (bMove)
							{
								iValue *= 2;
							}
							
							int iDeath = aiDeathZone[GC.getMap().plotNumINLINE(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE())];
							
							bool bForceMove = false;
							if (iDeath)
							{
								iValue /= 10;
							}
							else if (bIsInDanger && (iPathTurns <= 2) && (0 == iPopulationValue))
							{
								if (getPathLastNode()->m_iData1 == 0)
								{
									if (!pLoopPlot->isAdjacentOwned())
									{
										int iRand = GC.getGame().getSorenRandNum(2500, "AI Pirate Retreat");
										iValue += iRand;
										if (iRand > 1000)
										{
											iValue += GC.getGame().getSorenRandNum(2500, "AI Pirate Retreat");
											bForceMove = true;
										}
									}
								}
							}
							
							if (!bForceMove)
							{
								iValue /= iPathTurns + 1;
							}
							
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = bForceMove ? pLoopPlot : getPathEndTurnPlot();
								pBestBlockadePlot = pLoopPlot;
								bBestIsForceMove = bForceMove;
								bBestIsMove = bMove;
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestBlockadePlot != NULL))
	{
		FAssert(canPlunder(pBestBlockadePlot));

		if (atPlot(pBestBlockadePlot))
		{
			getGroup()->pushMission(MISSION_PLUNDER, -1, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			if (bBestIsForceMove)
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
				if (bBestIsMove)
				{
					getGroup()->pushMission(MISSION_PLUNDER, -1, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BLOCKADE, pBestBlockadePlot);
				}
				return true;
			}
		}
	}

	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_seaBombardRange(int iMaxRange)
{
	PROFILE_FUNC();
	
	// cached values
	CvPlayerAI& kPlayer = GET_PLAYER(getOwnerINLINE());
	CvPlot* pPlot = plot();
	CvSelectionGroup* pGroup = getGroup();
	
	// can any unit in this group bombard?
	bool bHasBombardUnit = false;
	bool bBombardUnitCanBombardNow = false;
	CLLNode<IDInfo>* pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL && !bBombardUnitCanBombardNow)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);

		if (pLoopUnit->bombardRate() > 0)
		{
			bHasBombardUnit = true;

			if (pLoopUnit->canMove() && !pLoopUnit->isMadeAttack())
			{
				bBombardUnitCanBombardNow = true;
			}
		}
	}

	if (!bHasBombardUnit)
	{
		return false;
	}

	// best match
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestBombardPlot = NULL;
	int iBestValue = 0;
	
	// iterate over plots at each range
	for (int iDX = -(iMaxRange); iDX <= iMaxRange; iDX++)
	{
		for (int iDY = -(iMaxRange); iDY <= iMaxRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pPlot->getX_INLINE(), pPlot->getY_INLINE(), iDX, iDY);
			
			if (pLoopPlot != NULL && AI_plotValid(pLoopPlot))
			{
				CvCity* pBombardCity = bombardTarget(pLoopPlot);

				if (pBombardCity != NULL && isEnemy(pBombardCity->getTeam(), pLoopPlot) && pBombardCity->getDefenseDamage() < GC.getMAX_CITY_DEFENSE_DAMAGE())
				{
					int iPathTurns;
					if (generatePath(pLoopPlot, 0, true, &iPathTurns))
					{
						int iValue = (AI_getUnitAIType() == UNITAI_ASSAULT_SEA) ? 0 : 1; 
						
						iValue += (kPlayer.AI_plotTargetMissionAIs(pBombardCity->plot(), MISSIONAI_ASSAULT, NULL, 2) * 3);
						iValue += (kPlayer.AI_adjacentPotentialAttackers(pBombardCity->plot(), true));
						
						if (iValue > 0)
						{
							iValue *= 1000;

							iValue /= (iPathTurns + 1);
							
							if (iPathTurns == 1)
							{
								//Prefer to have movement remaining to Bombard + Plunder
								iValue *= 1 + std::min(2, getPathLastNode()->m_iData1);
							}

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
								pBestBombardPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}
	
	if ((pBestPlot != NULL) && (pBestBombardPlot != NULL))
	{
		if (atPlot(pBestBombardPlot))
		{
			// if we are at the plot from which to bombard, and we have a unit that can bombard this turn, do it
			if (bBombardUnitCanBombardNow && pGroup->canBombard(pBestBombardPlot))
			{
				getGroup()->pushMission(MISSION_BOMBARD, -1, -1, 0, false, false, MISSIONAI_BLOCKADE, pBestBombardPlot);

				// if city bombarded enough, wake up any units that were waiting to bombard this city
				CvCity* pBombardCity = bombardTarget(pBestBombardPlot); // is NULL if city cannot be bombarded any more
				if (pBombardCity == NULL || pBombardCity->getDefenseDamage() < ((GC.getMAX_CITY_DEFENSE_DAMAGE()*5)/6))
				{
					kPlayer.AI_wakePlotTargetMissionAIs(pBestBombardPlot, MISSIONAI_BLOCKADE, getGroup());
				}
			}
			// otherwise, skip until next turn, when we will surely bombard
			else if (canPlunder(pBestBombardPlot))
			{
				getGroup()->pushMission(MISSION_PLUNDER, -1, -1, 0, false, false, MISSIONAI_BLOCKADE, pBestBombardPlot);
			}
			else
			{
				getGroup()->pushMission(MISSION_SKIP);
			}

			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BLOCKADE, pBestBombardPlot);
			return true;
		}
	}

	return false;
}



// Returns true if a mission was pushed...
bool CvUnitAI::AI_pillage(int iBonusValueThreshold)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestPillagePlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	pBestPillagePlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot) && !(pLoopPlot->isBarbarian()))
		{
			if (potentialWarAction(pLoopPlot))
			{
			    CvCity * pWorkingCity = pLoopPlot->getWorkingCity();

			    if (pWorkingCity != NULL)
			    {
                    if (!(pWorkingCity == area()->getTargetCity(getOwnerINLINE())) && canPillage(pLoopPlot))
                    {
                        if (!(pLoopPlot->isVisibleEnemyUnit(this)))
                        {
                            if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_PILLAGE, getGroup(), 1) == 0)
                            {
                                if (generatePath(pLoopPlot, 0, true, &iPathTurns))
                                {
                                    iValue = AI_pillageValue(pLoopPlot, iBonusValueThreshold);

                                    iValue *= 1000;

                                    iValue /= (iPathTurns + 1);

									// if not at war with this plot owner, then devalue plot if we already inside this owner's borders
									// (because declaring war will pop us some unknown distance away)
									if (!isEnemy(pLoopPlot->getTeam()) && plot()->getTeam() == pLoopPlot->getTeam())
									{
										iValue /= 10;
									}

                                    if (iValue > iBestValue)
                                    {
                                        iBestValue = iValue;
                                        pBestPlot = getPathEndTurnPlot();
                                        pBestPillagePlot = pLoopPlot;
                                    }
                                }
                            }
                        }
                    }
			    }
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestPillagePlot != NULL))
	{
		if (atPlot(pBestPillagePlot) && !isEnemy(pBestPillagePlot->getTeam()))
		{
			//getGroup()->groupDeclareWar(pBestPillagePlot, true);
			// rather than declare war, just find something else to do, since we may already be deep in enemy territory
			return false;
		}
		
		if (atPlot(pBestPillagePlot))
		{
			if (isEnemy(pBestPillagePlot->getTeam()))
			{
				getGroup()->pushMission(MISSION_PILLAGE, -1, -1, 0, false, false, MISSIONAI_PILLAGE, pBestPillagePlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_PILLAGE, pBestPillagePlot);
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_canPillage(CvPlot& kPlot) const
{
	if (isEnemy(kPlot.getTeam(), &kPlot))
	{
		return true;
	}

	if (!kPlot.isOwned())
	{
		bool bPillageUnowned = true;

		for (int iPlayer = 0; iPlayer < MAX_CIV_PLAYERS && bPillageUnowned; ++iPlayer)
		{
			int iIndx;
			CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iPlayer);
			if (!isEnemy(kLoopPlayer.getTeam(), &kPlot))
			{
				for (CvCity* pCity = kLoopPlayer.firstCity(&iIndx); NULL != pCity; pCity = kLoopPlayer.nextCity(&iIndx))
				{
					if (kPlot.getPlotGroup((PlayerTypes)iPlayer) == pCity->plot()->getPlotGroup((PlayerTypes)iPlayer))
					{
						bPillageUnowned = false;
						break;
					}

				}
			}
		}

		if (bPillageUnowned)
		{
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_pillageRange(int iRange, int iBonusValueThreshold)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestPillagePlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	iSearchRange = AI_searchRange(iRange);

	iBestValue = 0;
	pBestPlot = NULL;
	pBestPillagePlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot) && !(pLoopPlot->isBarbarian()))
				{
					if (potentialWarAction(pLoopPlot))
					{
                        CvCity * pWorkingCity = pLoopPlot->getWorkingCity();

                        if (pWorkingCity != NULL)
                        {
                            if (!(pWorkingCity == area()->getTargetCity(getOwnerINLINE())) && canPillage(pLoopPlot))
                            {
                                if (!(pLoopPlot->isVisibleEnemyUnit(this)))
                                {
                                    if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_PILLAGE, getGroup()) == 0)
                                    {
                                        if (generatePath(pLoopPlot, 0, true, &iPathTurns))
                                        {
                                            if (getPathLastNode()->m_iData1 == 0)
                                            {
                                                iPathTurns++;
                                            }

                                            if (iPathTurns <= iRange)
                                            {
                                                iValue = AI_pillageValue(pLoopPlot, iBonusValueThreshold);

                                                iValue *= 1000;

                                                iValue /= (iPathTurns + 1);

												// if not at war with this plot owner, then devalue plot if we already inside this owner's borders
												// (because declaring war will pop us some unknown distance away)
												if (!isEnemy(pLoopPlot->getTeam()) && plot()->getTeam() == pLoopPlot->getTeam())
												{
													iValue /= 10;
												}

                                                if (iValue > iBestValue)
                                                {
                                                    iBestValue = iValue;
                                                    pBestPlot = getPathEndTurnPlot();
                                                    pBestPillagePlot = pLoopPlot;
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestPillagePlot != NULL))
	{
		if (atPlot(pBestPillagePlot) && !isEnemy(pBestPillagePlot->getTeam()))
		{
			//getGroup()->groupDeclareWar(pBestPillagePlot, true);
			// rather than declare war, just find something else to do, since we may already be deep in enemy territory
			return false;
		}
		
		if (atPlot(pBestPillagePlot))
		{
			if (isEnemy(pBestPillagePlot->getTeam()))
			{
				getGroup()->pushMission(MISSION_PILLAGE, -1, -1, 0, false, false, MISSIONAI_PILLAGE, pBestPillagePlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_PILLAGE, pBestPillagePlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_found()
{
	PROFILE_FUNC();
//
//	CvPlot* pLoopPlot;
//	CvPlot* pBestPlot;
//	CvPlot* pBestFoundPlot;
//	int iPathTurns;
//	int iValue;
//	int iBestValue;
//	int iI;
//
//	iBestValue = 0;
//	pBestPlot = NULL;
//	pBestFoundPlot = NULL;
//
//	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
//	{
//		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);
//
//		if (AI_plotValid(pLoopPlot) && (pLoopPlot != plot() || GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(pLoopPlot, 1) <= pLoopPlot->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE())))
//		{
//			if (canFound(pLoopPlot))
//			{
//				iValue = pLoopPlot->getFoundValue(getOwnerINLINE());
//
//				if (iValue > 0)
//				{
//					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
//					{
//						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_FOUND, getGroup(), 3) == 0)
//						{
//							if (generatePath(pLoopPlot, MOVE_SAFE_TERRITORY, true, &iPathTurns))
//							{
//								iValue *= 1000;
//
//								iValue /= (iPathTurns + 1);
//
//								if (iValue > iBestValue)
//								{
//									iBestValue = iValue;
//									pBestPlot = getPathEndTurnPlot();
//									pBestFoundPlot = pLoopPlot;
//								}
//							}
//						}
//					}
//				}
//			}
//		}
//	}

	int iPathTurns;
	int iValue;
	int iBestFoundValue = 0;
	int iBestFlags = MOVE_SAFE_TERRITORY; // 7.23
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestFoundPlot = NULL;

	for (int iI = 0; iI < GET_PLAYER(getOwnerINLINE()).AI_getNumCitySites(); iI++)
	{
		CvPlot* pCitySitePlot = GET_PLAYER(getOwnerINLINE()).AI_getCitySite(iI);
		if (pCitySitePlot->getArea() == getArea())
		{
			if (canFound(pCitySitePlot))
			{
				if (!(pCitySitePlot->isVisibleEnemyUnit(this)))
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCitySitePlot, MISSIONAI_FOUND, getGroup()) == 0)
					{
						if (getGroup()->canDefend() || GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCitySitePlot, MISSIONAI_GUARD_CITY) > 0)
						{
							// 7.23 mit Begleitschutz auch ueber fremdes Land im Frieden
							int iFlags = PAESettlePathFlags(this, pCitySitePlot, true, &iPathTurns);
							if (iFlags != 0)
							{
								iValue = pCitySitePlot->getFoundValue(getOwnerINLINE());
								iValue *= 1000;
								iValue /= (iPathTurns + 1);
								if (iValue > iBestFoundValue)
								{
									iBestFoundValue = iValue;
									iBestFlags = iFlags;
									pBestPlot = getPathEndTurnPlot();
									pBestFoundPlot = pCitySitePlot;
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestFoundPlot != NULL))
	{
		if (atPlot(pBestFoundPlot))
		{
			getGroup()->pushMission(MISSION_FOUND, -1, -1, 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), iBestFlags, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_foundRange(int iRange, bool bFollow)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestFoundPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	iSearchRange = AI_searchRange(iRange);

	iBestValue = 0;
	pBestPlot = NULL;
	pBestFoundPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot) && (pLoopPlot != plot() || GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(pLoopPlot, 1) <= pLoopPlot->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE())))
				{
					if (canFound(pLoopPlot))
					{
						iValue = pLoopPlot->getFoundValue(getOwnerINLINE());

						if (iValue > iBestValue)
						{
							if (!(pLoopPlot->isVisibleEnemyUnit(this)))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_FOUND, getGroup(), 3) == 0)
								{
									if (generatePath(pLoopPlot, MOVE_SAFE_TERRITORY, true, &iPathTurns))
									{
										if (iPathTurns <= iRange)
										{
											iBestValue = iValue;
											pBestPlot = getPathEndTurnPlot();
											pBestFoundPlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestFoundPlot != NULL))
	{
		if (atPlot(pBestFoundPlot))
		{
			getGroup()->pushMission(MISSION_FOUND, -1, -1, 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
		else if (!bFollow)
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_assaultSeaTransport(bool bBarbarian)
{
	PROFILE_FUNC();

	bool bIsAttackCity = (getUnitAICargo(UNITAI_ATTACK_CITY) > 0);
	
	FAssert(getGroup()->hasCargo());
	//FAssert(bIsAttackCity || getGroup()->getUnitAICargo(UNITAI_ATTACK) > 0);

	if (!canCargoAllMove())
	{
		return false;
	}

	std::vector<CvUnit*> aGroupCargo;
	CLLNode<IDInfo>* pUnitNode = plot()->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = plot()->nextUnitNode(pUnitNode);
		CvUnit* pTransport = pLoopUnit->getTransportUnit();
		if (pTransport != NULL && pTransport->getGroup() == getGroup())
		{
			aGroupCargo.push_back(pLoopUnit);
		}
	}

	int iCargo = getGroup()->getCargo();
	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestAssaultPlot = NULL;

	for (int iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->isCoastalLand())
		{
			if (pLoopPlot->isOwned())
			{
				if (((bBarbarian || !pLoopPlot->isBarbarian())) || GET_PLAYER(getOwnerINLINE()).isMinorCiv())
				{
					if (isPotentialEnemy(pLoopPlot->getTeam(), pLoopPlot))
					{
						int iTargetCities = pLoopPlot->area()->getCitiesPerPlayer(pLoopPlot->getOwnerINLINE());
						if (iTargetCities > 0)
						{
							bool bCanCargoAllUnload = true;
							int iVisibleEnemyDefenders = pLoopPlot->getNumVisibleEnemyDefenders(this);
							if (iVisibleEnemyDefenders > 0)
							{
								for (uint i = 0; i < aGroupCargo.size(); ++i)
								{
									CvUnit* pAttacker = aGroupCargo[i];
									CvUnit* pDefender = pLoopPlot->getBestDefender(NO_PLAYER, pAttacker->getOwnerINLINE(), pAttacker, true);
									if (pDefender == NULL || !pAttacker->canAttack(*pDefender))
									{
										bCanCargoAllUnload = false;
										break;
									}
								}
							}

							if (bCanCargoAllUnload)
							{
								int iPathTurns;
								if (generatePath(pLoopPlot, 0, true, &iPathTurns))
								{
									int iValue = 1;

									if (!bIsAttackCity)
									{
										iValue += (AI_pillageValue(pLoopPlot, 15) * 10);
									}

									int iAssaultsHere = GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_ASSAULT, getGroup());

									iValue += (iAssaultsHere * 100);

									CvCity* pCity = pLoopPlot->getPlotCity();

									if (pCity == NULL)
									{
										for (int iJ = 0; iJ < NUM_DIRECTION_TYPES; iJ++)
										{
											CvPlot* pAdjacentPlot = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), ((DirectionTypes)iJ));

											if (pAdjacentPlot != NULL)
											{
												pCity = pAdjacentPlot->getPlotCity();

												if (pCity != NULL)
												{
													if (pCity->getOwnerINLINE() == pLoopPlot->getOwnerINLINE())
													{
														break;
													}
													else
													{
														pCity = NULL;
													}
												}
											}
										}
									}

									if (pCity != NULL)
									{
										FAssert(isPotentialEnemy(pCity->getTeam(), pLoopPlot));

										if (!(pLoopPlot->isRiverCrossing(directionXY(pLoopPlot, pCity->plot()))))
										{
											iValue += (50 * -(GC.getRIVER_ATTACK_MODIFIER()));
										}

										iValue += 15 * (pLoopPlot->defenseModifier(getTeam(), false));
										iValue += 1000;
										iValue += (GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pCity->plot()) * 200);

										if (iPathTurns == 1)
										{
											iValue += GC.getGameINLINE().getSorenRandNum(50, "AI Assault");
										}
									}

									FAssert(iPathTurns > 0);

									if (iPathTurns == 1)
									{
										if (pCity != NULL)
										{
											if (pCity->area()->getNumCities() > 1)
											{
												iValue *= 2;
											}
										}
									}

									iValue *= 1000;

									if (iTargetCities <= iAssaultsHere)
									{
										iValue /= 2;
									}

									if (iTargetCities == 1)
									{
										if (iCargo > 7)
										{
											iValue *= 3;
											iValue /= iCargo - 4;
										}
									}

									if (pLoopPlot->isCity())
									{
										if (iVisibleEnemyDefenders * 3 > iCargo)
										{
											iValue /= 10;
										}
										else
										{
											iValue *= iCargo;
											iValue /= std::max(1, (iVisibleEnemyDefenders * 3));
										}
									}
									else
									{
										if (0 == iVisibleEnemyDefenders)
										{
											iValue *= 4;
											iValue /= 3;
										}
										else
										{
											iValue /= iVisibleEnemyDefenders;
										}
									}

									// if more than 3 turns to get there, then put some randomness into our preference of distance
									// +/- 33%
									if (iPathTurns > 3)
									{
										int iPathAdjustment = GC.getGameINLINE().getSorenRandNum(67, "AI Assault Target");

										iPathTurns *= 66 + iPathAdjustment;
										iPathTurns /= 100;
									}

									iValue /= (iPathTurns + 1);

									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = getPathEndTurnPlot();
										pBestAssaultPlot = pLoopPlot;
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestAssaultPlot != NULL))
	{
		FAssert(!(pBestPlot->isImpassable()));

		if ((pBestPlot == pBestAssaultPlot) || (stepDistance(pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pBestAssaultPlot->getX_INLINE(), pBestAssaultPlot->getY_INLINE()) == 1))
		{
			if (atPlot(pBestAssaultPlot))
			{
				getGroup()->unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestAssaultPlot->getX_INLINE(), pBestAssaultPlot->getY_INLINE(), 0, false, false, MISSIONAI_ASSAULT, pBestAssaultPlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_ASSAULT, pBestAssaultPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_settlerSeaTransport()
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	CvPlot* pLoopPlot;
	CvPlot* pPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestFoundPlot;
	CvArea* pWaterArea;
	bool bValid;
	int iValue;
	int iBestValue;
	int iI;

	FAssert(getCargo() > 0);
	FAssert(getUnitAICargo(UNITAI_SETTLE) > 0);

	if (!canCargoAllMove())
	{
		return false;
	}

	//New logic should allow some new tricks like 
	//unloading settlers when a better site opens up locally
	//and delivering settlers
	//to inland sites

	pWaterArea = plot()->waterArea();
	FAssertMsg(pWaterArea != NULL, "Ship out of water?");

	CvUnit* pSettlerUnit = NULL;
	pPlot = plot();
	pUnitNode = pPlot->headUnitNode();

	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pPlot->nextUnitNode(pUnitNode);

		if (pLoopUnit->getTransportUnit() == this)
		{
			if (pLoopUnit->AI_getUnitAIType() == UNITAI_SETTLE)
			{
				pSettlerUnit = pLoopUnit;
				break;
			}
		}
	}
	
	FAssert(pSettlerUnit != NULL);
	
	int iAreaBestFoundValue = 0;
	CvPlot* pAreaBestPlot = NULL;

	int iOtherAreaBestFoundValue = 0;
	CvPlot* pOtherAreaBestPlot = NULL;

	for (iI = 0; iI < GET_PLAYER(getOwnerINLINE()).AI_getNumCitySites(); iI++)
	{
		CvPlot* pCitySitePlot = GET_PLAYER(getOwnerINLINE()).AI_getCitySite(iI);
		if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCitySitePlot, MISSIONAI_FOUND, getGroup()) == 0)
		{
			iValue = pCitySitePlot->getFoundValue(getOwnerINLINE());
			if (pCitySitePlot->getArea() == getArea())
			{
				if (iValue > iAreaBestFoundValue)
				{
					iAreaBestFoundValue = iValue;
					pAreaBestPlot = pCitySitePlot;
				}
			}
			else
			{
				if (iValue > iOtherAreaBestFoundValue)
				{
					iOtherAreaBestFoundValue = iValue;
					pOtherAreaBestPlot = pCitySitePlot;
				}
			}
		}
	}
	if ((0 == iAreaBestFoundValue) && (0 == iOtherAreaBestFoundValue))
	{
		return false;
	}
	
	if (iAreaBestFoundValue > iOtherAreaBestFoundValue)
	{
		//let the settler walk.
		unloadAll();
		return true;
	}
	
	iBestValue = 0;
	pBestPlot = NULL;
	pBestFoundPlot = NULL;

	for (iI = 0; iI < GET_PLAYER(getOwnerINLINE()).AI_getNumCitySites(); iI++)
	{
		CvPlot* pCitySitePlot = GET_PLAYER(getOwnerINLINE()).AI_getCitySite(iI);
		if (!(pCitySitePlot->isVisibleEnemyUnit(this)))
		{
			if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCitySitePlot, MISSIONAI_FOUND, getGroup(), 4) == 0)
			{
				int iPathTurns;
				if (generatePath(pCitySitePlot, 0, true, &iPathTurns))
				{
					iValue = pCitySitePlot->getFoundValue(getOwnerINLINE());
					iValue *= 1000;
					iValue /= (2 + iPathTurns);
					
					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = getPathEndTurnPlot();
						pBestFoundPlot = pCitySitePlot;
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestFoundPlot != NULL))
	{
		FAssert(!(pBestPlot->isImpassable()));

		if ((pBestPlot == pBestFoundPlot) || (stepDistance(pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pBestFoundPlot->getX_INLINE(), pBestFoundPlot->getY_INLINE()) == 1))
		{
			if (atPlot(pBestFoundPlot))
			{
				unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestFoundPlot->getX_INLINE(), pBestFoundPlot->getY_INLINE(), 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
	}

	//Try original logic
	//(sometimes new logic breaks)
	pPlot = plot();

	iBestValue = 0;
	pBestPlot = NULL;
	pBestFoundPlot = NULL;
	
	int iMinFoundValue = GET_PLAYER(getOwnerINLINE()).AI_getMinFoundValue();

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->isCoastalLand())
		{
			iValue = pLoopPlot->getFoundValue(getOwnerINLINE());

			if ((iValue > iBestValue) && (iValue >= iMinFoundValue))
			{
				bValid = false;

				pUnitNode = pPlot->headUnitNode();

				while (pUnitNode != NULL)
				{
					pLoopUnit = ::getUnit(pUnitNode->m_data);
					pUnitNode = pPlot->nextUnitNode(pUnitNode);

					if (pLoopUnit->getTransportUnit() == this)
					{
						if (pLoopUnit->canFound(pLoopPlot))
						{
							bValid = true;
							break;
						}
					}
				}

				if (bValid)
				{
					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_FOUND, getGroup(), 4) == 0)
						{
							if (generatePath(pLoopPlot, 0, true))
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
								pBestFoundPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}
	
	if ((pBestPlot != NULL) && (pBestFoundPlot != NULL))
	{
		FAssert(!(pBestPlot->isImpassable()));

		if ((pBestPlot == pBestFoundPlot) || (stepDistance(pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pBestFoundPlot->getX_INLINE(), pBestFoundPlot->getY_INLINE()) == 1))
		{
			if (atPlot(pBestFoundPlot))
			{
				unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestFoundPlot->getX_INLINE(), pBestFoundPlot->getY_INLINE(), 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_FOUND, pBestFoundPlot);
			return true;
		}
	}
	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_settlerSeaFerry()
{
	PROFILE_FUNC();

	FAssert(getCargo() > 0);
	FAssert(getUnitAICargo(UNITAI_WORKER) > 0);

	if (!canCargoAllMove())
	{
		return false;
	}

	CvArea* pWaterArea = plot()->waterArea();
	FAssertMsg(pWaterArea != NULL, "Ship out of water?");

	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	
	CvCity* pLoopCity;
	int iLoop;
	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		int iValue = pLoopCity->AI_getWorkersNeeded();
		if (iValue > 0)
		{
			iValue -= GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_FOUND, getGroup());
			if (iValue > 0)
			{
				int iPathTurns;
				if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
				{
					iValue += std::max(0, (GET_PLAYER(getOwnerINLINE()).AI_neededWorkers(pLoopCity->area()) - GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(pLoopCity->area(), UNITAI_WORKER)));
					iValue *= 1000;
					iValue /= 4 + iPathTurns;
					if (atPlot(pLoopCity->plot()))
					{
						iValue += 100;
					}
					else
					{
						iValue += GC.getGame().getSorenRandNum(100, "AI settler sea ferry");
					}
					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = pLoopCity->plot();							
					}
				}
			}
		}
	}
	
	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_FOUND, pBestPlot);
			return true;
		}
	}
	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_specialSeaTransportMissionary()
{
	PROFILE_FUNC();

	CLLNode<IDInfo>* pUnitNode;
	CvCity* pCity;
	CvUnit* pMissionaryUnit;
	CvUnit* pLoopUnit;
	CvPlot* pLoopPlot;
	CvPlot* pPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestSpreadPlot;
	int iPathTurns;
	int iValue;
	int iCorpValue;
	int iBestValue;
	int iI, iJ;
	bool bExecutive = false;

	FAssert(getCargo() > 0);
	FAssert(getUnitAICargo(UNITAI_MISSIONARY) > 0);

	if (!canCargoAllMove())
	{
		return false;
	}

	pPlot = plot();

	pMissionaryUnit = NULL;

	pUnitNode = pPlot->headUnitNode();

	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pPlot->nextUnitNode(pUnitNode);

		if (pLoopUnit->getTransportUnit() == this)
		{
			if (pLoopUnit->AI_getUnitAIType() == UNITAI_MISSIONARY)
			{
				pMissionaryUnit = pLoopUnit;
				break;
			}
		}
	}

	if (pMissionaryUnit == NULL)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;
	pBestSpreadPlot = NULL;

	// XXX what about non-coastal cities?
	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->isCoastalLand())
		{
			pCity = pLoopPlot->getPlotCity();

			if (pCity != NULL)
			{
				iValue = 0;
				iCorpValue = 0;

				for (iJ = 0; iJ < GC.getNumReligionInfos(); iJ++)
				{
					if (pMissionaryUnit->canSpread(pLoopPlot, ((ReligionTypes)iJ)))
					{
						if (GET_PLAYER(getOwnerINLINE()).getStateReligion() == ((ReligionTypes)iJ))
						{
							iValue += 3;
						}

						if (GET_PLAYER(getOwnerINLINE()).hasHolyCity((ReligionTypes)iJ))
						{
							iValue++;
						}
					}
				}

				for (iJ = 0; iJ < GC.getNumCorporationInfos(); iJ++)
				{
					if (pMissionaryUnit->canSpreadCorporation(pLoopPlot, ((CorporationTypes)iJ)))
					{
						if (GET_PLAYER(getOwnerINLINE()).hasHeadquarters((CorporationTypes)iJ))
						{
							iCorpValue += 3;
						}
					}
				}

				if (iValue > 0)
				{
					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_SPREAD, getGroup()) == 0)
						{
							if (generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								iValue *= pCity->getPopulation();

								if (pCity->getOwnerINLINE() == getOwnerINLINE())
								{
									iValue *= 4;
								}
								else if (pCity->getTeam() == getTeam())
								{
									iValue *= 3;
								}

								if (pCity->getReligionCount() == 0)
								{
									iValue *= 2;
								}

								iValue /= (pCity->getReligionCount() + 1);

								FAssert(iPathTurns > 0);

								if (iPathTurns == 1)
								{
									iValue *= 2;
								}

								iValue *= 1000;

								iValue /= (iPathTurns + 1);

								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = getPathEndTurnPlot();
									pBestSpreadPlot = pLoopPlot;
									bExecutive = false;
								}
							}
						}
					}
				}

				if (iCorpValue > 0)
				{
					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_SPREAD_CORPORATION, getGroup()) == 0)
						{
							if (generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								iCorpValue *= pCity->getPopulation();

								FAssert(iPathTurns > 0);

								if (iPathTurns == 1)
								{
/************************************************************************************************/
/* UNOFFICIAL_PATCH                       02/22/10                                jdog5000      */
/*                                                                                              */
/* Bugfix                                                                                       */
/************************************************************************************************/
/* original bts code
									iValue *= 2;
*/
									iCorpValue *= 2;
/************************************************************************************************/
/* UNOFFICIAL_PATCH                        END                                                  */
/************************************************************************************************/
								}

								iCorpValue *= 1000;

								iCorpValue /= (iPathTurns + 1);

								if (iCorpValue > iBestValue)
								{
									iBestValue = iCorpValue;
									pBestPlot = getPathEndTurnPlot();
									pBestSpreadPlot = pLoopPlot;
									bExecutive = true;
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestSpreadPlot != NULL))
	{
		FAssert(!(pBestPlot->isImpassable()) || canMoveImpassable());

		if ((pBestPlot == pBestSpreadPlot) || (stepDistance(pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pBestSpreadPlot->getX_INLINE(), pBestSpreadPlot->getY_INLINE()) == 1))
		{
			if (atPlot(pBestSpreadPlot))
			{
				unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestSpreadPlot->getX_INLINE(), pBestSpreadPlot->getY_INLINE(), 0, false, false, bExecutive ? MISSIONAI_SPREAD_CORPORATION : MISSIONAI_SPREAD, pBestSpreadPlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, bExecutive ? MISSIONAI_SPREAD_CORPORATION : MISSIONAI_SPREAD, pBestSpreadPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_specialSeaTransportSpy()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	CvPlot* pBestSpyPlot;
	PlayerTypes eBestPlayer;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI;

	FAssert(getCargo() > 0);
	FAssert(getUnitAICargo(UNITAI_SPY) > 0);

	if (!canCargoAllMove())
	{
		return false;
	}

	iBestValue = 0;
	eBestPlayer = NO_PLAYER;

	for (iI = 0; iI < MAX_CIV_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive())
		{
			if (GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_getAttitude((PlayerTypes)iI) <= ATTITUDE_ANNOYED)
				{
					iValue = GET_PLAYER((PlayerTypes)iI).getTotalPopulation();

					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						eBestPlayer = ((PlayerTypes)iI);
					}
				}
			}
		}
	}

	if (eBestPlayer == NO_PLAYER)
	{
		return false;
	}

	pBestPlot = NULL;
	pBestSpyPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->isCoastalLand())
		{
			if (pLoopPlot->getOwnerINLINE() == eBestPlayer)
			{
				iValue = pLoopPlot->area()->getCitiesPerPlayer(eBestPlayer);

				if (iValue > 0)
				{
					if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_ATTACK_SPY, getGroup(), 4) == 0)
					{
						if (generatePath(pLoopPlot, 0, true, &iPathTurns))
						{
							iValue *= 1000;

							iValue /= (iPathTurns + 1);

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = getPathEndTurnPlot();
								pBestSpyPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestSpyPlot != NULL))
	{
		FAssert(!(pBestPlot->isImpassable()));

		if ((pBestPlot == pBestSpyPlot) || (stepDistance(pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pBestSpyPlot->getX_INLINE(), pBestSpyPlot->getY_INLINE()) == 1))
		{
			if (atPlot(pBestSpyPlot))
			{
				unloadAll(); // XXX is this dangerous (not pushing a mission...) XXX air units?
				return true;
			}
			else
			{
				getGroup()->pushMission(MISSION_MOVE_TO, pBestSpyPlot->getX_INLINE(), pBestSpyPlot->getY_INLINE(), 0, false, false, MISSIONAI_ATTACK_SPY, pBestSpyPlot);
				return true;
			}
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_ATTACK_SPY, pBestSpyPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_carrierSeaTransport()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pLoopPlotAir;
	CvPlot* pBestPlot;
	CvPlot* pBestCarrierPlot;
	int iMaxAirRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;
	int iI;

	// XXX maybe protect land troops?

	iMaxAirRange = 0;

	std::vector<CvUnit*> aCargoUnits;
	getCargoUnits(aCargoUnits);
	for (uint i = 0; i < aCargoUnits.size(); ++i)
	{
		iMaxAirRange = std::max(iMaxAirRange, aCargoUnits[i]->airRange());
	}

	if (iMaxAirRange == 0)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;
	pBestCarrierPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->isAdjacentToLand())
			{
				iValue = 0;

				for (iDX = -(iMaxAirRange); iDX <= iMaxAirRange; iDX++)
				{
					for (iDY = -(iMaxAirRange); iDY <= iMaxAirRange; iDY++)
					{
						pLoopPlotAir = plotXY(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), iDX, iDY);

						if (pLoopPlotAir != NULL)
						{
							if (plotDistance(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), pLoopPlotAir->getX_INLINE(), pLoopPlotAir->getY_INLINE()) <= iMaxAirRange)
							{
								if (!(pLoopPlotAir->isBarbarian()))
								{
									if (potentialWarAction(pLoopPlotAir))
									{
										if (pLoopPlotAir->isCity())
										{
											iValue++;
										}

										if (pLoopPlotAir->getImprovementType() != NO_IMPROVEMENT)
										{
											iValue ++;
										}
									}
								}
							}
						}
					}
				}

				if (iValue > 0)
				{
					if (!(pLoopPlot->isVisibleEnemyUnit(this)))
					{
						bool bStealth = (getInvisibleType() != NO_INVISIBLE);
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_CARRIER, getGroup(), bStealth ? 5 : 3) <= (bStealth ? 0 : 3))
						{
							if (generatePath(pLoopPlot, 0, true, &iPathTurns))
							{
								iValue *= 1000;
								
								for (int iDirection = 0; iDirection < NUM_DIRECTION_TYPES; iDirection++)
								{
									CvPlot* pDirectionPlot = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), (DirectionTypes)iDirection);
									if (pDirectionPlot != NULL)
									{
										if (pDirectionPlot->isCity() && isEnemy(pDirectionPlot->getTeam(), pLoopPlot))
										{
											iValue /= 2;
											break;
										}
									}
								}

								iValue += (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_ASSAULT, getGroup(), 2) * 2000);

								iValue /= (iPathTurns + 1);

								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = getPathEndTurnPlot();
									pBestCarrierPlot = pLoopPlot;
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestCarrierPlot != NULL))
	{
		if (atPlot(pBestCarrierPlot))
		{
			if (getGroup()->hasCargo())
			{
				CvPlot* pPlot = plot();

				int iNumUnits = pPlot->getNumUnits();

				for (int i = 0; i < iNumUnits; ++i)
				{
					bool bDone = true;
					CLLNode<IDInfo>* pUnitNode = pPlot->headUnitNode();
					while (pUnitNode != NULL)
					{
						CvUnit* pCargoUnit = ::getUnit(pUnitNode->m_data);
						pUnitNode = pPlot->nextUnitNode(pUnitNode);
					
						if (pCargoUnit->isCargo())
						{
							FAssert(pCargoUnit->getTransportUnit() != NULL);
							if (pCargoUnit->getOwnerINLINE() == getOwnerINLINE() && (pCargoUnit->getTransportUnit()->getGroup() == getGroup()) && (pCargoUnit->getDomainType() == DOMAIN_AIR))
							{
								if (pCargoUnit->canMove() && pCargoUnit->isGroupHead())
								{
									// careful, this might kill the cargo group
									if (pCargoUnit->getGroup()->AI_update())
									{
										bDone = false;
										break;
									}
								}
							}
						}
					}

					if (bDone)
					{
						break;
					}
				}
			}

			if (canPlunder(pBestCarrierPlot))
			{
				getGroup()->pushMission(MISSION_PLUNDER, -1, -1, 0, false, false, MISSIONAI_CARRIER, pBestCarrierPlot);
			}
			else
			{
				getGroup()->pushMission(MISSION_SKIP);
			}
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_CARRIER, pBestCarrierPlot);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_connectPlot(CvPlot* pPlot, int iRange)
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	int iLoop;

	FAssert(canBuildRoute());

	if (!(pPlot->isVisibleEnemyUnit(this)))
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pPlot, MISSIONAI_BUILD, getGroup(), iRange) == 0)
		{
			if (generatePath(pPlot, MOVE_SAFE_TERRITORY, true))
			{
				for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
				{
					if (!(pPlot->isConnectedTo(pLoopCity)))
					{
						FAssertMsg(pPlot->getPlotCity() != pLoopCity, "pPlot->getPlotCity() is not expected to be equal with pLoopCity");

						if (plot()->getPlotGroup(getOwnerINLINE()) == pLoopCity->plot()->getPlotGroup(getOwnerINLINE()))
						{
							getGroup()->pushMission(MISSION_ROUTE_TO, pPlot->getX_INLINE(), pPlot->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_BUILD, pPlot);
							return true;
						}
					}
				}

				for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
				{
					if (!(pPlot->isConnectedTo(pLoopCity)))
					{
						FAssertMsg(pPlot->getPlotCity() != pLoopCity, "pPlot->getPlotCity() is not expected to be equal with pLoopCity");

						if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
						{
							if (generatePath(pLoopCity->plot(), MOVE_SAFE_TERRITORY, true))
							{
								if (atPlot(pPlot)) // need to test before moving...
								{
									getGroup()->pushMission(MISSION_ROUTE_TO, pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_BUILD, pPlot);
								}
								else
								{
									getGroup()->pushMission(MISSION_ROUTE_TO, pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_BUILD, pPlot);
									getGroup()->pushMission(MISSION_ROUTE_TO, pPlot->getX_INLINE(), pPlot->getY_INLINE(), MOVE_SAFE_TERRITORY, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pPlot);
								}

								return true;
							}
						}
					}
				}
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_improveCity(CvCity* pCity)
{
	PROFILE_FUNC();

	CvPlot* pBestPlot;
	BuildTypes eBestBuild;
	MissionTypes eMission;

	if (AI_bestCityBuild(pCity, &pBestPlot, &eBestBuild, NULL, this))
	{
		FAssertMsg(pBestPlot != NULL, "BestPlot is not assigned a valid value");
		FAssertMsg(eBestBuild != NO_BUILD, "BestBuild is not assigned a valid value");
		FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");
		if ((plot()->getWorkingCity() != pCity) || (GC.getBuildInfo(eBestBuild).getRoute() != NO_ROUTE))
		{
			eMission = MISSION_ROUTE_TO;
		}
		else
		{
			eMission = MISSION_MOVE_TO;
			if (NULL != pBestPlot && generatePath(pBestPlot) && (getPathLastNode()->m_iData2 == 1) && (getPathLastNode()->m_iData1 == 0))
			{
				if (pBestPlot->getRouteType() != NO_ROUTE)
				{
					eMission = MISSION_ROUTE_TO;
				}
			}
			else if (plot()->getRouteType() == NO_ROUTE)
			{
				int iPlotMoveCost = 0;
				iPlotMoveCost = ((plot()->getFeatureType() == NO_FEATURE) ? GC.getTerrainInfo(plot()->getTerrainType()).getMovementCost() : GC.getFeatureInfo(plot()->getFeatureType()).getMovementCost());

				if (plot()->isHills())
				{
					iPlotMoveCost += GC.getHILLS_EXTRA_MOVEMENT();
				}
				if (iPlotMoveCost > 1)
				{
					eMission = MISSION_ROUTE_TO;
				}
			}
		}
		
		eBestBuild = AI_betterPlotBuild(pBestPlot, eBestBuild);

		getGroup()->pushMission(eMission, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
		getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);

		return true;
	}

	return false;
}

bool CvUnitAI::AI_improveLocalPlot(int iRange, CvCity* pIgnoreCity)
{
	
	int iX, iY;
	
	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;
	BuildTypes eBestBuild = NO_BUILD;
	
	for (iX = -iRange; iX <= iRange; iX++)
	{
		for (iY = -iRange; iY <= iRange; iY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iX, iY);
			if ((pLoopPlot != NULL) && (pLoopPlot->isCityRadius()))
			{
				CvCity* pCity = pLoopPlot->getWorkingCity();
				if ((NULL != pCity) && (pCity->getOwnerINLINE() == getOwnerINLINE()))
				{

					// PAE: Only improve plots that are being worked, except bonus plots
					if (!pLoopPlot->isBeingWorked() && pLoopPlot->getBonusType(getTeam()) == NO_BONUS) continue;

					if ((NULL == pIgnoreCity) || (pCity != pIgnoreCity))
					{
						if (AI_plotValid(pLoopPlot))
						{
							int iIndex = pCity->getCityPlotIndex(pLoopPlot);
							if (iIndex != CITY_HOME_PLOT)
							{
								if (((NULL == pIgnoreCity) || ((pCity->AI_getWorkersNeeded() > 0) && (pCity->AI_getWorkersHave() < (1 + pCity->AI_getWorkersNeeded() * 2 / 3)))) && (pCity->AI_getBestBuild(iIndex) != NO_BUILD))
								{
									if (canBuild(pLoopPlot, pCity->AI_getBestBuild(iIndex)))
									{
										bool bAllowed = true;

										if (GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_SAFE_AUTOMATION))
										{
											if (pLoopPlot->getImprovementType() != NO_IMPROVEMENT && pLoopPlot->getImprovementType() != GC.getDefineINT("RUINS_IMPROVEMENT"))
											{
												bAllowed = false;
											}
										}

										if (bAllowed)
										{
											if (pLoopPlot->getImprovementType() != NO_IMPROVEMENT && GC.getBuildInfo(pCity->AI_getBestBuild(iIndex)).getImprovement() != NO_IMPROVEMENT)
											{
												bAllowed = false;
											}
										}

										if (bAllowed)
										{
											int iValue = pCity->AI_getBestBuildValue(iIndex);
											int iPathTurns;
											if (generatePath(pLoopPlot, 0, true, &iPathTurns))
											{
												int iMaxWorkers = 1;
												if (plot() == pLoopPlot)
												{
													iValue *= 3;
													iValue /= 2;
												}
												else if (getPathLastNode()->m_iData1 == 0)
												{
													iPathTurns++;
												}
												else if (iPathTurns <= 1)
												{
													iMaxWorkers = AI_calculatePlotWorkersNeeded(pLoopPlot, pCity->AI_getBestBuild(iIndex));											
												}

												if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup()) < iMaxWorkers)
												{
													iValue *= 1000;
													iValue /= 1 + iPathTurns;

													if (iValue > iBestValue)
													{
														iBestValue = iValue;
														pBestPlot = pLoopPlot;
														eBestBuild = pCity->AI_getBestBuild(iIndex);
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}
	
	if (pBestPlot != NULL)
	{
	    FAssertMsg(eBestBuild != NO_BUILD, "BestBuild is not assigned a valid value");
	    FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");

		FAssert(pBestPlot->getWorkingCity() != NULL);
		if (NULL != pBestPlot->getWorkingCity())
		{
			pBestPlot->getWorkingCity()->AI_changeWorkersHave(+1);

			if (plot()->getWorkingCity() != NULL)
			{
				plot()->getWorkingCity()->AI_changeWorkersHave(-1);
			}
		}
		MissionTypes eMission = MISSION_MOVE_TO;

		int iPathTurns;
		if (generatePath(pBestPlot, 0, true, &iPathTurns) && (getPathLastNode()->m_iData2 == 1) && (getPathLastNode()->m_iData1 == 0))
		{
			if (pBestPlot->getRouteType() != NO_ROUTE)
			{
				eMission = MISSION_ROUTE_TO;
			}				
		}
		else if (plot()->getRouteType() == NO_ROUTE)
		{
			int iPlotMoveCost = 0;
			iPlotMoveCost = ((plot()->getFeatureType() == NO_FEATURE) ? GC.getTerrainInfo(plot()->getTerrainType()).getMovementCost() : GC.getFeatureInfo(plot()->getFeatureType()).getMovementCost());

			if (plot()->isHills())
			{
				iPlotMoveCost += GC.getHILLS_EXTRA_MOVEMENT();
			}
			if (iPlotMoveCost > 1)
			{
				eMission = MISSION_ROUTE_TO;
			}
		}
		
		eBestBuild = AI_betterPlotBuild(pBestPlot, eBestBuild);

		getGroup()->pushMission(eMission, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
		getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);
		return true;
	}
	
	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_nextCityToImprove(CvCity* pCity)
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvPlot* pPlot;
	CvPlot* pBestPlot;
	BuildTypes eBuild;
	BuildTypes eBestBuild;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	eBestBuild = NO_BUILD;
	pBestPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (pLoopCity != pCity)
		{
			//iValue = pLoopCity->AI_totalBestBuildValue(area());
			int iWorkersNeeded = pLoopCity->AI_getWorkersNeeded();
			int iWorkersHave = pLoopCity->AI_getWorkersHave();
			
			iValue = std::max(0, iWorkersNeeded - iWorkersHave) * 100;
			iValue += iWorkersNeeded * 10;
			iValue *= (iWorkersNeeded + 1);
			iValue /= (iWorkersHave + 1);

			if (iValue > 0)
			{
				if (AI_bestCityBuild(pLoopCity, &pPlot, &eBuild, NULL, this))
				{
					FAssert(pPlot != NULL);
					FAssert(eBuild != NO_BUILD);

					iValue *= 1000;

					if (pLoopCity->isCapital())
					{
					    iValue *= 2;
					}

					generatePath(pPlot, 0, true, &iPathTurns);
					iValue /= (iPathTurns + 1);

					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						eBestBuild = eBuild;
						pBestPlot = pPlot;
						FAssert(!atPlot(pBestPlot) || NULL == pCity || pCity->AI_getWorkersNeeded() == 0 || pCity->AI_getWorkersHave() > pCity->AI_getWorkersNeeded() + 1);
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
	    FAssertMsg(eBestBuild != NO_BUILD, "BestBuild is not assigned a valid value");
	    FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");
	    if (plot()->getWorkingCity() != NULL)
	    {
			plot()->getWorkingCity()->AI_changeWorkersHave(-1);
	    }

		FAssert(pBestPlot->getWorkingCity() != NULL || GC.getBuildInfo(eBestBuild).getImprovement() == NO_IMPROVEMENT);
		if (NULL != pBestPlot->getWorkingCity())
		{
			pBestPlot->getWorkingCity()->AI_changeWorkersHave(+1);
		}
		
		eBestBuild = AI_betterPlotBuild(pBestPlot, eBestBuild);

		getGroup()->pushMission(MISSION_ROUTE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
		getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_nextCityToImproveAirlift()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	if (getGroup()->getNumUnits() > 1)
	{
		return false;
	}

	pCity = plot()->getPlotCity();

	if (pCity == NULL)
	{
		return false;
	}

	if (pCity->getMaxAirlift() == 0)
	{
		return false;
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (pLoopCity != pCity)
		{
			if (canAirliftAt(pCity->plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
			{
				iValue = pLoopCity->AI_totalBestBuildValue(pLoopCity->area());

				if (iValue > iBestValue)
				{
					iBestValue = iValue;
					pBestPlot = pLoopCity->plot();
					FAssert(pLoopCity != pCity);
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRLIFT, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_irrigateTerritory()
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	ImprovementTypes eImprovement;
	BuildTypes eBuild;
	BuildTypes eBestBuild;
	BuildTypes eBestTempBuild;
	BonusTypes eNonObsoleteBonus;
	bool bValid;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iBestTempBuildValue;
	int iI, iJ;

	iBestValue = 0;
	eBestBuild = NO_BUILD;
	pBestPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE()) // XXX team???
			{
				if (pLoopPlot->getWorkingCity() == NULL)
				{
					eImprovement = pLoopPlot->getImprovementType();

					if ((eImprovement == NO_IMPROVEMENT) || !(GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_SAFE_AUTOMATION) && !(eImprovement == (GC.getDefineINT("RUINS_IMPROVEMENT")))))
					{
						if ((eImprovement == NO_IMPROVEMENT) || !(GC.getImprovementInfo(eImprovement).isCarriesIrrigation()))
						{
							eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(getTeam());

							if ((eImprovement == NO_IMPROVEMENT) || (eNonObsoleteBonus == NO_BONUS) || !(GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus)))
							{
								if (pLoopPlot->isIrrigationAvailable(true))
								{
									iBestTempBuildValue = MAX_INT;
									eBestTempBuild = NO_BUILD;

									// 7.24 auf anschliessbarer Ressource nur Bewaesserer bauen, die sie anschliessen
									bool bOnlyBonusImprovement = CvPlot::isPAEBonusConnectable(eNonObsoleteBonus);

									for (iJ = 0; iJ < GC.getNumBuildInfos(); iJ++)
									{
										eBuild = ((BuildTypes)iJ);
										FAssertMsg(eBuild < GC.getNumBuildInfos(), "Invalid Build");

										if (GC.getBuildInfo(eBuild).getImprovement() != NO_IMPROVEMENT)
										{
											if (bOnlyBonusImprovement && !GC.getImprovementInfo((ImprovementTypes)(GC.getBuildInfo(eBuild).getImprovement())).isImprovementBonusTrade(eNonObsoleteBonus))
											{
												continue;
											}
											if (GC.getImprovementInfo((ImprovementTypes)(GC.getBuildInfo(eBuild).getImprovement())).isCarriesIrrigation())
											{
												if (canBuild(pLoopPlot, eBuild))
												{
													iValue = 10000;

													iValue /= (GC.getBuildInfo(eBuild).getTime() + 1);

													// XXX feature production???

													if (iValue < iBestTempBuildValue)
													{
														iBestTempBuildValue = iValue;
														eBestTempBuild = eBuild;
													}
												}
											}
										}
									}

									if (eBestTempBuild != NO_BUILD)
									{
										bValid = true;

										if (GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_LEAVE_FORESTS))
										{
											if (pLoopPlot->getFeatureType() != NO_FEATURE)
											{
												if (GC.getBuildInfo(eBestTempBuild).isFeatureRemove(pLoopPlot->getFeatureType()))
												{
													if (GC.getFeatureInfo(pLoopPlot->getFeatureType()).getYieldChange(YIELD_PRODUCTION) > 0)
													{
														bValid = false;
													}
												}
											}
										}

										if (bValid)
										{
											if (!(pLoopPlot->isVisibleEnemyUnit(this)))
											{
												if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup(), 1) == 0)
												{
													if (generatePath(pLoopPlot, 0, true, &iPathTurns)) // XXX should this actually be at the top of the loop? (with saved paths and all...)
													{
														iValue = 10000;

														iValue /= (iPathTurns + 1);

														if (iValue > iBestValue)
														{
															iBestValue = iValue;
															eBestBuild = eBestTempBuild;
															pBestPlot = pLoopPlot;
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssertMsg(eBestBuild != NO_BUILD, "BestBuild is not assigned a valid value");
		FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");

		getGroup()->pushMission(MISSION_ROUTE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
		getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);

		return true;
	}

	return false;
}

bool CvUnitAI::AI_fortTerritory(bool bCanal, bool bAirbase)
{
	int iBestValue = 0;
	BuildTypes eBestBuild = NO_BUILD;
	CvPlot* pBestPlot = NULL;

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	for (int iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE()) // XXX team???
			{
				if (pLoopPlot->getImprovementType() == NO_IMPROVEMENT && !pLoopPlot->isPAENextToCity(getOwnerINLINE())) // 7.23 kein Fort direkt neben der Stadt
				{
					int iValue = 0;
					iValue += bCanal ? kOwner.AI_getPlotCanalValue(pLoopPlot) : 0;
					iValue += bAirbase ? kOwner.AI_getPlotAirbaseValue(pLoopPlot) : 0;

					if (iValue > 0)
					{
						int iBestTempBuildValue = MAX_INT;
						BuildTypes eBestTempBuild = NO_BUILD;

						for (int iJ = 0; iJ < GC.getNumBuildInfos(); iJ++)
						{
							BuildTypes eBuild = ((BuildTypes)iJ);
							FAssertMsg(eBuild < GC.getNumBuildInfos(), "Invalid Build");

							if (GC.getBuildInfo(eBuild).getImprovement() != NO_IMPROVEMENT)
							{
								if (GC.getImprovementInfo((ImprovementTypes)(GC.getBuildInfo(eBuild).getImprovement())).isActsAsCity())
								{
								    if (GC.getImprovementInfo((ImprovementTypes)(GC.getBuildInfo(eBuild).getImprovement())).getDefenseModifier() > 0)
								    {
                                        if (canBuild(pLoopPlot, eBuild))
                                        {
                                            iValue = 10000;

                                            iValue /= (GC.getBuildInfo(eBuild).getTime() + 1);

                                            if (iValue < iBestTempBuildValue)
                                            {
                                                iBestTempBuildValue = iValue;
                                                eBestTempBuild = eBuild;
                                            }
                                        }
                                    }
								}
							}
						}

						if (eBestTempBuild != NO_BUILD)
						{
							if (!(pLoopPlot->isVisibleEnemyUnit(this)))
							{
								bool bValid = true;

								if (GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_LEAVE_FORESTS))
								{
									if (pLoopPlot->getFeatureType() != NO_FEATURE)
									{
										if (GC.getBuildInfo(eBestTempBuild).isFeatureRemove(pLoopPlot->getFeatureType()))
										{
											if (GC.getFeatureInfo(pLoopPlot->getFeatureType()).getYieldChange(YIELD_PRODUCTION) > 0)
											{
												bValid = false;
											}
										}
									}
								}

								if (bValid)
								{
									if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup(), 3) == 0)
									{
										int iPathTurns;
										if (generatePath(pLoopPlot, 0, true, &iPathTurns))
										{
											iValue *= 1000;
											iValue /= (iPathTurns + 1);

											if (iValue > iBestValue)
											{
												iBestValue = iValue;
												eBestBuild = eBestTempBuild;
												pBestPlot = pLoopPlot;
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssertMsg(eBestBuild != NO_BUILD, "BestBuild is not assigned a valid value");
		FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");

		getGroup()->pushMission(MISSION_ROUTE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pBestPlot);
		getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);

		return true;
	}
	return false;
}

// Returns true if a mission was pushed...
// 7.24 Ressource im eigenen Stadtradius, die nur wegen Grenzgefahr gesperrt ist
// kein sichtbarer Feind im Umkreis 3 um Ziel und Bautrupp, Ressource fehlt dem Spieler noch
static bool PAEBonusBorderDangerOnly(const CvUnit* pUnit, CvPlot* pPlot, BonusTypes eBonus)
{
	if (pUnit->getDomainType() != DOMAIN_LAND || pPlot->getWorkingCity() == NULL)
	{
		return false;
	}
	CvPlayerAI& kOwner = GET_PLAYER(pUnit->getOwnerINLINE());
	if (kOwner.getNumTradeableBonuses(eBonus) > 0)
	{
		return false;
	}
	if (kOwner.AI_isPlotThreatened(pPlot, 3, false) || kOwner.AI_isPlotThreatened(pUnit->plot(), 3, false))
	{
		return false;
	}
	return true;
}

bool CvUnitAI::AI_improveBonus(int iMinValue, CvPlot** ppBestPlot, BuildTypes* peBestBuild, int* piBestValue)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	ImprovementTypes eImprovement;
	BuildTypes eBuild;
	BuildTypes eBestBuild;
	BuildTypes eBestTempBuild;
	BonusTypes eNonObsoleteBonus;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iBestTempBuildValue;
	int iBestResourceValue;
	int iI, iJ;
	bool bBestBuildIsRoute = false;
	bool bBestBorderOnly = false; // 7.24

	bool bCanRoute;
	bool bIsConnected;

	iBestValue = 0;
	iBestResourceValue = 0;
	eBestBuild = NO_BUILD;
	pBestPlot = NULL;

	bCanRoute = canBuildRoute();

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE() && AI_plotValid(pLoopPlot))
		{
			bool bCanImprove = (pLoopPlot->area() == area());
			if (!bCanImprove)
			{
				if (DOMAIN_SEA == getDomainType() && pLoopPlot->isWater() && plot()->isAdjacentToArea(pLoopPlot->area()))
				{
					bCanImprove = true;
				}
			}

			if (bCanImprove)
			{
				eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(getTeam());

				if (eNonObsoleteBonus != NO_BONUS)
				{
				    bIsConnected = pLoopPlot->isConnectedToCapital(getOwnerINLINE());
                    if ((pLoopPlot->getWorkingCity() != NULL) || (bIsConnected || bCanRoute))
                    {
                        eImprovement = pLoopPlot->getImprovementType();

                        bool bDoImprove = false;
                        
                        if (eImprovement == NO_IMPROVEMENT)
                        {
                            bDoImprove = true;
                        }
                        // 7.21: Handelsposten im eigenen Stadtradius durch eine echte Modernisierung ersetzen
                        else if (eImprovement == (ImprovementTypes)PAE_INFO_TYPE("IMPROVEMENT_HANDELSPOSTEN") && pLoopPlot->getWorkingCity() != NULL)
                        {
                        	bDoImprove = true;
                        }
                        else if (GC.getImprovementInfo(eImprovement).isActsAsCity() || GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus))
                        {
                        	bDoImprove = false;
                        }
                        else if (eImprovement == (ImprovementTypes)(GC.getDefineINT("RUINS_IMPROVEMENT")))
                        {
                            bDoImprove = true;
                        }
                        else if (!GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_SAFE_AUTOMATION))
                        {
                        	bDoImprove = true;
                        }

                        iBestTempBuildValue = MAX_INT;
                        eBestTempBuild = NO_BUILD;

                        if (bDoImprove)
                        {
                            for (iJ = 0; iJ < GC.getNumBuildInfos(); iJ++)
                            {
                                eBuild = ((BuildTypes)iJ);

                                if (GC.getBuildInfo(eBuild).getImprovement() != NO_IMPROVEMENT)
                                {
                                    if (GC.getImprovementInfo((ImprovementTypes) GC.getBuildInfo(eBuild).getImprovement()).isImprovementBonusTrade(eNonObsoleteBonus) || (!pLoopPlot->isCityRadius() && GC.getImprovementInfo((ImprovementTypes) GC.getBuildInfo(eBuild).getImprovement()).isActsAsCity()))
                                    {
                                        if (canBuild(pLoopPlot, eBuild))
                                        {
                                        	if ((pLoopPlot->getFeatureType() == NO_FEATURE) || !GC.getBuildInfo(eBuild).isFeatureRemove(pLoopPlot->getFeatureType()) || !GET_PLAYER(getOwnerINLINE()).isOption(PLAYEROPTION_LEAVE_FORESTS))
                                        	{
												iValue = 10000;

												iValue /= (GC.getBuildInfo(eBuild).getTime() + 1);

												// XXX feature production???

												if (iValue < iBestTempBuildValue)
												{
													iBestTempBuildValue = iValue;
													eBestTempBuild = eBuild;
												}
                                        	}
                                        }
                                    }
                                }
                            }
                        }
                        if (eBestTempBuild == NO_BUILD)
                        {
                        	bDoImprove = false;
                        }

                        if ((eBestTempBuild != NO_BUILD) || (bCanRoute && !bIsConnected))
                        {
                        	// 7.23 Arbeitsboote nur durch eigenes oder neutrales Gebiet, in fremdem Wasser sinken sie (PAE_Unit)
                        	bool bPath = generatePath(pLoopPlot, (getDomainType() == DOMAIN_SEA) ? MOVE_SAFE_TERRITORY : 0, true, &iPathTurns);
                        	// 7.24 Grenzgefahr ohne Feind in der Naehe sperrt fehlende Ressourcen nicht mehr fuer immer
                        	bool bBorderOnly = false;
                        	if (!bPath && bDoImprove && PAEBonusBorderDangerOnly(this, pLoopPlot, eNonObsoleteBonus))
                        	{
                        		bPath = generatePath(pLoopPlot, MOVE_IGNORE_DANGER, true, &iPathTurns);
                        		bBorderOnly = bPath;
                        	}
                        	if (bPath)
							{
								iValue = GET_PLAYER(getOwnerINLINE()).AI_bonusVal(eNonObsoleteBonus);
											
								if (bDoImprove)
								{
									eImprovement = (ImprovementTypes)GC.getBuildInfo(eBestTempBuild).getImprovement();
									FAssert(eImprovement != NO_IMPROVEMENT);
									//iValue += (GC.getImprovementInfo((ImprovementTypes) GC.getBuildInfo(eBestTempBuild).getImprovement()))
									iValue += 5 * pLoopPlot->calculateImprovementYieldChange(eImprovement, YIELD_FOOD, getOwnerINLINE(), false);
									iValue += 5 * pLoopPlot->calculateNatureYield(YIELD_FOOD, getTeam(), (pLoopPlot->getFeatureType() == NO_FEATURE) ? true : GC.getBuildInfo(eBestTempBuild).isFeatureRemove(pLoopPlot->getFeatureType()));
								}

								iValue += std::max(0, 100 * GC.getBonusInfo(eNonObsoleteBonus).getAIObjective());

								if (GET_PLAYER(getOwnerINLINE()).getNumTradeableBonuses(eNonObsoleteBonus) == 0)
								{
									iValue *= 2;
								}
								
								int iMaxWorkers = 1;
								if ((eBestTempBuild != NO_BUILD) && (!GC.getBuildInfo(eBestTempBuild).isKill()))
								{
									//allow teaming.
									iMaxWorkers = AI_calculatePlotWorkersNeeded(pLoopPlot, eBestTempBuild);
									if (getPathLastNode()->m_iData1 == 0)
									{
										iMaxWorkers = std::min((iMaxWorkers + 1) / 2, 1 + GET_PLAYER(getOwnerINLINE()).AI_baseBonusVal(eNonObsoleteBonus) / 20);
									}
								}
								
								if ((GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup()) < iMaxWorkers)
									&& (!bDoImprove || (pLoopPlot->getBuildTurnsLeft(eBestTempBuild, 0, 0) > (iPathTurns * 2 - 1))))
								{
									if (bDoImprove)
									{
										iValue *= 1000;
										
										if (atPlot(pLoopPlot))
										{
											iValue *= 3;
										}

										iValue /= (iPathTurns + 1);

										if (pLoopPlot->isCityRadius())
										{
											iValue *= 2;
										}

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											eBestBuild = eBestTempBuild;
											pBestPlot = pLoopPlot;
											bBestBuildIsRoute = false;
											bBestBorderOnly = bBorderOnly;
											iBestResourceValue = iValue;
										}
									}
									else
									{
										FAssert(bCanRoute && !bIsConnected);
										eImprovement = pLoopPlot->getImprovementType();
										if ((eImprovement != NO_IMPROVEMENT) && (GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus)))
										{
											iValue *= 1000;
											iValue /= (iPathTurns + 1);
											
											if (iValue > iBestValue)
											{
												iBestValue = iValue;
												eBestBuild = NO_BUILD;
												pBestPlot = pLoopPlot;
												bBestBuildIsRoute = true;
												bBestBorderOnly = false;
											}
										}
									}
								}
                        	}
                        }
                    }
				}
			}
		}
	}

	if ((iBestValue < iMinValue) && (NULL != ppBestPlot))
	{
		FAssert(NULL != peBestBuild);
		FAssert(NULL != piBestValue);
		
		*ppBestPlot = pBestPlot;
		*peBestBuild = eBestBuild;
		*piBestValue = iBestResourceValue;
	}

	if (pBestPlot != NULL)
	{
		if (eBestBuild != NO_BUILD)
		{
			FAssertMsg(!bBestBuildIsRoute, "BestBuild should not be a route");
			FAssertMsg(eBestBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");


			MissionTypes eBestMission = MISSION_MOVE_TO;
			
			// PAE
			if (bCanRoute) {
				if ((pBestPlot->getWorkingCity() == NULL) || !pBestPlot->getWorkingCity()->isConnectedToCapital())
				{
					eBestMission = MISSION_ROUTE_TO;
				}
				else
				{
					int iDistance = stepDistance(getX_INLINE(), getY_INLINE(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
					int iPathTurns;
					if (generatePath(pBestPlot, 0, false, &iPathTurns))
					{
						if (iPathTurns >= iDistance)
						{
							eBestMission = MISSION_ROUTE_TO;
						}
					}
				}
			}

			eBestBuild = AI_betterPlotBuild(pBestPlot, eBestBuild);
			int iMoveFlags = (getDomainType() == DOMAIN_SEA) ? MOVE_SAFE_TERRITORY : 0;
			// 7.24 Ressource nur durch Grenzgefahr gesperrt
			if (bBestBorderOnly)
			{
				iMoveFlags = MOVE_IGNORE_DANGER;
				eBestMission = MISSION_MOVE_TO;
				if (PAE_AI_LOG_ON(1) && PAEAILogOncePerTurn(getOwnerINLINE(), pBestPlot, 14))
				{
					BonusTypes eLogBonus = pBestPlot->getNonObsoleteBonusType(getTeam());
					PAEAILog("%s BAUTRUPP %s: baut %s auf %d/%d (%s) trotz Grenzgefahr, Grund: Ressource fehlt, kein Feind im Umkreis 3", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pBestPlot->getWorkingCity()->getName().GetCString()).c_str(), GC.getBuildInfo(eBestBuild).getType(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), (eLogBonus != NO_BONUS) ? GC.getBonusInfo(eLogBonus).getType() : "?");
				}
			}
			getGroup()->pushMission(eBestMission, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), iMoveFlags, false, false, MISSIONAI_BUILD, pBestPlot);
			getGroup()->pushMission(MISSION_BUILD, eBestBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pBestPlot);

			return true;
		}
		else if (bBestBuildIsRoute && bCanRoute) // PAE, thx to rucivfan
		{
			if (AI_connectPlot(pBestPlot))
			{
				return true;
			}
			/*else
			{
				// the plot may be connected, but not connected to capital, if capital is not on same area, or if civ has no capital (like barbarians)
				FAssertMsg(false, "Expected that a route could be built to eBestPlot");
			}*/
		}
		else
		{
			FAssert(false);
		}
	}

	return false;
}

//returns true if a mission is pushed
//if eBuild is NO_BUILD, assumes a route is desired.
bool CvUnitAI::AI_improvePlot(CvPlot* pPlot, BuildTypes eBuild)
{
	FAssert(pPlot != NULL);
	
	if (eBuild != NO_BUILD)
	{

		// PAE: KI baut nur im Radius einer Stadt (getWorkingCity == NULL: Feld liegt in keinem Stadtradius; ob es bewirtschaftet wird, sagt isBeingWorked)
		if (pPlot->getWorkingCity() == NULL) return false;
		// ------

		FAssertMsg(eBuild < GC.getNumBuildInfos(), "BestBuild is assigned a corrupt value");
		
		eBuild = AI_betterPlotBuild(pPlot, eBuild);
		if (!atPlot(pPlot))
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pPlot->getX_INLINE(), pPlot->getY_INLINE(), 0, false, false, MISSIONAI_BUILD, pPlot);
		}
		getGroup()->pushMission(MISSION_BUILD, eBuild, -1, 0, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pPlot);

		return true;
	}
	else if (canBuildRoute())
	{
		if (AI_connectPlot(pPlot))
		{
			return true;
		}
	}
	
	return false;
	
}

BuildTypes CvUnitAI::AI_betterPlotBuild(CvPlot* pPlot, BuildTypes eBuild)
{
	FAssert(pPlot != NULL);
	FAssert(eBuild != NO_BUILD);
	bool bBuildRoute = false;
	bool bClearFeature = false;
	
	FeatureTypes eFeature = pPlot->getFeatureType();
	
	CvBuildInfo& kOriginalBuildInfo = GC.getBuildInfo(eBuild);
	
	if (kOriginalBuildInfo.getRoute() != NO_ROUTE)
	{
		return eBuild;
	}
	
	int iWorkersNeeded = AI_calculatePlotWorkersNeeded(pPlot, eBuild);
	
	if ((pPlot->getBonusType() == NO_BONUS) && (pPlot->getWorkingCity() != NULL))
	{
		iWorkersNeeded = std::max(1, std::min(iWorkersNeeded, pPlot->getWorkingCity()->AI_getWorkersHave()));
	}
	
	if (eFeature != NO_FEATURE)
	{
		CvFeatureInfo& kFeatureInfo = GC.getFeatureInfo(eFeature);
		if (kOriginalBuildInfo.isFeatureRemove(eFeature))
		{
			// BTS
			/*
			if ((kOriginalBuildInfo.getImprovement() == NO_IMPROVEMENT) || (!pPlot->isBeingWorked() || (kFeatureInfo.getYieldChange(YIELD_FOOD) + kFeatureInfo.getYieldChange(YIELD_PRODUCTION)) <= 0))
			{
				bClearFeature = true;
			}
			*/
			// PAE
			if (kOriginalBuildInfo.getImprovement() == NO_IMPROVEMENT &&
					(
						kFeatureInfo.getYieldChange(YIELD_FOOD) < 0 ||
						kFeatureInfo.getYieldChange(YIELD_PRODUCTION) < 0 ||
						kFeatureInfo.getDefenseModifier() < 0 ||
						kFeatureInfo.getHealthPercent() < 0
					)
				)
			{
				bClearFeature = true;
			}
		}
		
		if ((kFeatureInfo.getMovementCost() > 1) && (iWorkersNeeded > 1))
		{
			bBuildRoute = true;
		}
	}
	
	if (pPlot->getBonusType() != NO_BONUS)
	{
		bBuildRoute = true;
	}
	else if (pPlot->isHills())
	{
		if ((GC.getHILLS_EXTRA_MOVEMENT() > 0) && (iWorkersNeeded > 1))
		{
			bBuildRoute = true;
		}
	}
	
	if (pPlot->getRouteType() != NO_ROUTE)
	{
		bBuildRoute = false;
	}
	
	BuildTypes eBestBuild = NO_BUILD;
	int iBestValue = 0;
	for (int iBuild = 0; iBuild < GC.getNumBuildInfos(); iBuild++)
	{
		BuildTypes eBuild = ((BuildTypes)iBuild);
		CvBuildInfo& kBuildInfo = GC.getBuildInfo(eBuild);
		
		
		RouteTypes eRoute = (RouteTypes)kBuildInfo.getRoute();
		if ((bBuildRoute && (eRoute != NO_ROUTE)) || (bClearFeature && kBuildInfo.isFeatureRemove(eFeature)))
		{
			if (canBuild(pPlot, eBuild))
			{
				int iValue = 10000;
				
				if (bBuildRoute && (eRoute != NO_ROUTE))
				{
					iValue *= (1 + GC.getRouteInfo(eRoute).getValue());
					iValue /= 2;
					
					if (pPlot->getBonusType() != NO_BONUS)
					{
						iValue *= 2;
					}
					
					if (pPlot->getWorkingCity() != NULL)
					{
						iValue *= 2 + iWorkersNeeded + ((pPlot->isHills() && (iWorkersNeeded > 1)) ? 2 * GC.getHILLS_EXTRA_MOVEMENT() : 0);
						iValue /= 3;
					}
					ImprovementTypes eImprovement = (ImprovementTypes)kOriginalBuildInfo.getImprovement();
					if (eImprovement != NO_IMPROVEMENT)
					{
						int iRouteMultiplier = ((GC.getImprovementInfo(eImprovement).getRouteYieldChanges(eRoute, YIELD_FOOD)) * 100);
						iRouteMultiplier += ((GC.getImprovementInfo(eImprovement).getRouteYieldChanges(eRoute, YIELD_PRODUCTION)) * 100);
						iRouteMultiplier += ((GC.getImprovementInfo(eImprovement).getRouteYieldChanges(eRoute, YIELD_COMMERCE)) * 60);
						iValue *= 100 + iRouteMultiplier;
						iValue /= 100;
					}
					
					int iPlotGroupId = -1;
					for (int iDirection = 0; iDirection < NUM_DIRECTION_TYPES; iDirection++)
					{
						CvPlot* pLoopPlot = plotDirection(pPlot->getX_INLINE(), pPlot->getY_INLINE(), (DirectionTypes)iDirection);
						if (pLoopPlot != NULL)
						{
							if (pPlot->isRiver() || (pLoopPlot->getRouteType() != NO_ROUTE))
							{
								CvPlotGroup* pLoopGroup = pLoopPlot->getPlotGroup(getOwnerINLINE());
								if (pLoopGroup != NULL)
								{
									if (pLoopGroup->getID() != -1)
									{
										if (pLoopGroup->getID() != iPlotGroupId)
										{
											//This plot bridges plot groups, so route it.
											iValue *= 4;
											break;
										}
										else
										{
											iPlotGroupId = pLoopGroup->getID();
										}
									}
								}
							}
						}
					}	
				}

				iValue /= (kBuildInfo.getTime() + 1);

				if (iValue > iBestValue)
				{
					iBestValue = iValue;
					eBestBuild = eBuild;
				}
			}
		}
	}
	
	if (eBestBuild == NO_BUILD)
	{
		return eBuild;
	}
	return eBestBuild;	
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_connectBonus(bool bTestTrade)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	BonusTypes eNonObsoleteBonus;
	int iI;

	// XXX how do we make sure that we can build roads???

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE()) // XXX team???
			{
				eNonObsoleteBonus = pLoopPlot->getNonObsoleteBonusType(getTeam());

				if (eNonObsoleteBonus != NO_BONUS)
				{
					if (!(pLoopPlot->isConnectedToCapital()))
					{
						if (!bTestTrade || ((pLoopPlot->getImprovementType() != NO_IMPROVEMENT) && (GC.getImprovementInfo(pLoopPlot->getImprovementType()).isImprovementBonusTrade(eNonObsoleteBonus))))
						{
							if (AI_connectPlot(pLoopPlot))
							{
								return true;
							}
						}
					}
				}
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_connectCity()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	int iLoop;

	// XXX how do we make sure that we can build roads???

    pLoopCity = plot()->getWorkingCity();
    if (pLoopCity != NULL)
    {
        if (AI_plotValid(pLoopCity->plot()))
        {
            if (!(pLoopCity->isConnectedToCapital()))
            {
                if (AI_connectPlot(pLoopCity->plot(), 1))
                {
                    return true;
                }
            }
        }
    }

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			if (!(pLoopCity->isConnectedToCapital()))
			{
				if (AI_connectPlot(pLoopCity->plot(), 1))
				{
					return true;
				}
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_routeCity()
{
	PROFILE_FUNC();

	CvCity* pRouteToCity;
	CvCity* pLoopCity;
	int iLoop;

	FAssert(canBuildRoute());

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			pRouteToCity = pLoopCity->AI_getRouteToCity();

			if (pRouteToCity != NULL)
			{
				if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
				{
					if (generatePath(pLoopCity->plot(), MOVE_SAFE_TERRITORY, true))
					{
						if (!(pRouteToCity->plot()->isVisibleEnemyUnit(this)))
						{
							if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pRouteToCity->plot(), MISSIONAI_BUILD, getGroup()) == 0)
							{
								if (generatePath(pRouteToCity->plot(), MOVE_SAFE_TERRITORY, true))
								{
									getGroup()->pushMission(MISSION_ROUTE_TO, pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_BUILD, pRouteToCity->plot());
									getGroup()->pushMission(MISSION_ROUTE_TO, pRouteToCity->getX_INLINE(), pRouteToCity->getY_INLINE(), MOVE_SAFE_TERRITORY, (getGroup()->getLengthMissionQueue() > 0), false, MISSIONAI_BUILD, pRouteToCity->plot());

									return true;
								}
							}
						}
					}
				}
			}
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_routeTerritory(bool bImprovementOnly)
{
	PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	ImprovementTypes eImprovement;
	RouteTypes eBestRoute;
	bool bValid;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iI, iJ;

	// XXX how do we make sure that we can build roads???

	FAssert(canBuildRoute());

	iBestValue = 0;
	pBestPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (AI_plotValid(pLoopPlot))
		{
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE()) // XXX team???
			{
				eBestRoute = GET_PLAYER(getOwnerINLINE()).getBestRoute(pLoopPlot);

				if (eBestRoute != NO_ROUTE)
				{
					if (eBestRoute != pLoopPlot->getRouteType())
					{
						if (bImprovementOnly)
						{
							bValid = false;

							eImprovement = pLoopPlot->getImprovementType();

							if (eImprovement != NO_IMPROVEMENT)
							{
								for (iJ = 0; iJ < NUM_YIELD_TYPES; iJ++)
								{
									if (GC.getImprovementInfo(eImprovement).getRouteYieldChanges(eBestRoute, iJ) > 0)
									{
										bValid = true;
										break;
									}
								}
							}
						}
						else
						{
							bValid = true;
						}

						if (bValid)
						{
							if (!(pLoopPlot->isVisibleEnemyUnit(this)))
							{
								if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_BUILD, getGroup(), 1) == 0)
								{
									if (generatePath(pLoopPlot, MOVE_SAFE_TERRITORY, true, &iPathTurns))
									{
										iValue = 10000;

										iValue /= (iPathTurns + 1);

										if (iValue > iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = pLoopPlot;
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_ROUTE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_BUILD, pBestPlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_travelToUpgradeCity()
{
	// is there a city which can upgrade us?
	CvCity* pUpgradeCity = getUpgradeCity(/*bSearch*/ true);
	if (pUpgradeCity != NULL)
	{
		// cache some stuff
		CvPlot* pPlot = plot();
		bool bSeaUnit = (getDomainType() == DOMAIN_SEA);
		bool bCanAirliftUnit = (getDomainType() == DOMAIN_LAND);
		bool bShouldSkipToUpgrade = (getDomainType() != DOMAIN_AIR);

		// if we at the upgrade city, stop, wait to get upgraded
		if (pUpgradeCity->plot() == pPlot)
		{
			if (!bShouldSkipToUpgrade)
			{
				return false;
			}
			
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}

		if (DOMAIN_AIR == getDomainType())
		{
			FAssert(!atPlot(pUpgradeCity->plot()));
			getGroup()->pushMission(MISSION_MOVE_TO, pUpgradeCity->getX_INLINE(), pUpgradeCity->getY_INLINE());
			return true;
		}

		// find the closest city
		CvCity* pClosestCity = pPlot->getPlotCity();
		bool bAtClosestCity = (pClosestCity != NULL);
		if (pClosestCity == NULL)
		{
			pClosestCity = pPlot->getWorkingCity();
		}
		if (pClosestCity == NULL)
		{
			pClosestCity = GC.getMapINLINE().findCity(getX_INLINE(), getY_INLINE(), NO_PLAYER, getTeam(), true, bSeaUnit);
		}

		// can we path to the upgrade city?
		int iUpgradeCityPathTurns;
		CvPlot* pThisTurnPlot = NULL;
		bool bCanPathToUpgradeCity = generatePath(pUpgradeCity->plot(), 0, true, &iUpgradeCityPathTurns);
		if (bCanPathToUpgradeCity)
		{
			pThisTurnPlot = getPathEndTurnPlot();
		}
		
		// if we close to upgrade city, head there 
		if (NULL != pThisTurnPlot && NULL != pClosestCity && (pClosestCity == pUpgradeCity || iUpgradeCityPathTurns < 4))
		{
			FAssert(!atPlot(pThisTurnPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pThisTurnPlot->getX_INLINE(), pThisTurnPlot->getY_INLINE());
			return true;
		}
		
		// check for better airlift choice
		if (bCanAirliftUnit && NULL != pClosestCity && pClosestCity->getMaxAirlift() > 0)
		{
			// if we at the closest city, then do the airlift, or wait
			if (bAtClosestCity)
			{
				// can we do the airlift this turn?
				if (canAirliftAt(pClosestCity->plot(), pUpgradeCity->getX_INLINE(), pUpgradeCity->getY_INLINE()))
				{
					getGroup()->pushMission(MISSION_AIRLIFT, pUpgradeCity->getX_INLINE(), pUpgradeCity->getY_INLINE());
					return true;
				}
				// wait to do it next turn
				else
				{
					getGroup()->pushMission(MISSION_SKIP);
					return true;
				}
			}
			
			int iClosestCityPathTurns;
			CvPlot* pThisTurnPlotForAirlift = NULL;
			bool bCanPathToClosestCity = generatePath(pClosestCity->plot(), 0, true, &iClosestCityPathTurns);
			if (bCanPathToClosestCity)
			{
				pThisTurnPlotForAirlift = getPathEndTurnPlot();
			}
			
			// is the closest city closer pathing? If so, move toward closest city
			if (NULL != pThisTurnPlotForAirlift && (!bCanPathToUpgradeCity || iClosestCityPathTurns < iUpgradeCityPathTurns))
			{
				FAssert(!atPlot(pThisTurnPlotForAirlift));
				getGroup()->pushMission(MISSION_MOVE_TO, pThisTurnPlotForAirlift->getX_INLINE(), pThisTurnPlotForAirlift->getY_INLINE());
				return true;
			}
		}
		
		// did not have better airlift choice, go ahead and path to the upgrade city
		if (NULL != pThisTurnPlot)
		{
			FAssert(!atPlot(pThisTurnPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pThisTurnPlot->getX_INLINE(), pThisTurnPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}

// Returns true if a mission was pushed...
bool CvUnitAI::AI_retreatToCity(bool bPrimary, bool bAirlift, int iMaxPath)
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot = NULL;
	int iPathTurns;
	int iValue;
	int iBestValue = MAX_INT;
	int iPass;
	int iLoop;
	int iCurrentDanger = GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(plot());

	pCity = plot()->getPlotCity();


	if (0 == iCurrentDanger)
	{
		if (pCity != NULL)
		{
			if (pCity->getOwnerINLINE() == getOwnerINLINE())
			{
				if (!bPrimary || GET_PLAYER(getOwnerINLINE()).AI_isPrimaryArea(pCity->area()))
				{
					if (!bAirlift || (pCity->getMaxAirlift() > 0))
					{
						if (!(pCity->plot()->isVisibleEnemyUnit(this)))
						{
							getGroup()->pushMission(MISSION_SKIP);
							return true;
						}
					}
				}
			}
		}
	}

	for (iPass = 0; iPass < 4; iPass++)
	{
		for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
		{
			if (AI_plotValid(pLoopCity->plot()))
			{
				if (!bPrimary || GET_PLAYER(getOwnerINLINE()).AI_isPrimaryArea(pLoopCity->area()))
				{
					if (!bAirlift || (pLoopCity->getMaxAirlift() > 0))
					{
						if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
						{
							if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), ((iPass > 1) ? MOVE_IGNORE_DANGER : 0), true, &iPathTurns))
							{
								if (iPathTurns <= ((iPass == 2) ? 1 : iMaxPath))
								{
									if ((iPass > 0) || (getGroup()->canFight() || GET_PLAYER(getOwnerINLINE()).AI_getPlotDanger(pLoopCity->plot()) < iCurrentDanger))
									{
										iValue = iPathTurns;
										
										if (AI_getUnitAIType() == UNITAI_SETTLER_SEA)
										{
											iValue *= 1 + std::max(0, GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(pLoopCity->area(), UNITAI_SETTLE) - GET_PLAYER(getOwnerINLINE()).AI_totalAreaUnitAIs(pLoopCity->area(), UNITAI_SETTLER_SEA));
										}

										if (iValue < iBestValue)
										{
											iBestValue = iValue;
											pBestPlot = getPathEndTurnPlot();
											//FAssert(!atPlot(pBestPlot));
										}
									}
								}
							}
						}
					}
				}
			}
		}

		if (pBestPlot != NULL)
		{
			break;
		}
		else if (iPass == 0)
		{
			if (pCity != NULL)
			{
				if (pCity->getOwnerINLINE() == getOwnerINLINE())
				{
					if (!bPrimary || GET_PLAYER(getOwnerINLINE()).AI_isPrimaryArea(pCity->area()))
					{
						if (!bAirlift || (pCity->getMaxAirlift() > 0))
						{
							if (!(pCity->plot()->isVisibleEnemyUnit(this)))
							{
								getGroup()->pushMission(MISSION_SKIP);
								return true;
							}
						}
					}
				}
			}
		}

		if (getGroup()->alwaysInvisible())
		{
			break;
		}
	}

	if (pBestPlot != NULL)
	{
		//FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), ((iPass > 0) ? MOVE_IGNORE_DANGER : 0));
		return true;
	}

	if (pCity != NULL)
	{
		if (pCity->getTeam() == getTeam())
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_pickup(UnitAITypes eUnitAI)
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestPickupPlot;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	FAssert(cargoSpace() > 0);
	if (0 == cargoSpace())
	{
		return false;
	}

	pCity = plot()->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getOwnerINLINE() == getOwnerINLINE())
		{
			if (pCity->plot()->plotCount(PUF_isUnitAIType, eUnitAI, -1, getOwnerINLINE()) > 0)
			{
				if ((AI_getUnitAIType() != UNITAI_ASSAULT_SEA) || pCity->AI_isDefended(-1))
				{
					getGroup()->pushMission(MISSION_SKIP, -1, -1, 0, false, false, MISSIONAI_PICKUP, pCity->plot());
					return true;
				}
			}
		}
	}

	iBestValue = 0;
	pBestPlot = NULL;
	pBestPickupPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			
			if ((AI_getUnitAIType() != UNITAI_ASSAULT_SEA) || pLoopCity->AI_isDefended(-1))
			{
				int iCount = pLoopCity->plot()->plotCount(PUF_isUnitAIType, eUnitAI, -1, getOwnerINLINE(), NO_TEAM, PUF_isFiniteRange);
				iValue = iCount * 10;
				
				if (pLoopCity->getProductionUnitAI() == eUnitAI)
				{
					CvUnitInfo& kUnitInfo = GC.getUnitInfo(pLoopCity->getProductionUnit());
					if ((kUnitInfo.getDomainType() != DOMAIN_AIR) || kUnitInfo.getAirRange() > 0)
					{
						iValue++;
						iCount++;
					}
				}

				if (iValue > 0)
				{
					iValue += pLoopCity->getPopulation();

					if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
					{
						if (GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_PICKUP, getGroup()) < ((iCount + (cargoSpace() - 1)) / cargoSpace()))
						{
							if (!atPlot(pLoopCity->plot()) && generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
							{
								iValue *= 1000;

								iValue /= (iPathTurns + 1);

								if (iValue > iBestValue)
								{
									iBestValue = iValue;
									pBestPlot = pLoopCity->plot();
									pBestPickupPlot = pLoopCity->plot();
								}
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestPickupPlot != NULL))
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), 0, false, false, MISSIONAI_PICKUP, pBestPickupPlot);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_airOffensiveCity()
{
	PROFILE_FUNC();

	CvCity* pNearestEnemyCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iI;

	FAssert(canAirAttack() || nukeRange() >= 0);

	iBestValue = 0;
	pBestPlot = NULL;

	for (iI = 0; iI < GC.getMapINLINE().numPlotsINLINE(); iI++)
	{
		CvPlot* pLoopPlot = GC.getMapINLINE().plotByIndexINLINE(iI);

		if (pLoopPlot->isCity(true, getTeam()))
		{
			if (pLoopPlot->getTeam() == getTeam()) // XXX team???
			{
				CvCity* pLoopCity = pLoopPlot->getPlotCity();
				bool bValid = false;
				
				int iAirBaseValue = (pLoopCity != NULL) ? 0 : GET_PLAYER(getOwnerINLINE()).AI_getPlotAirbaseValue(pLoopPlot);
				iAirBaseValue /= 6;
				
				int iDefenders = pLoopPlot->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE());
				
				if (pLoopCity != NULL)
				{
					if (iDefenders > 2)
					{
						bValid = true;
						if (!pLoopCity->AI_isDanger())
						{
							iDefenders += 2;
						}
					}				
				}
				else if (iAirBaseValue > 0)
				{
					bValid = true;
				}
				

				
				if (bValid)
				{
					if (atPlot(pLoopPlot) || canMoveInto(pLoopPlot))
					{
						// XXX is in danger?
						iValue = iAirBaseValue;
						if (pLoopCity != NULL)
						{
							iValue = (pLoopCity->getPopulation() + 20);
							iValue += pLoopCity->AI_cityThreat();
						}

						if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
						{
							iValue *= 3;
							iValue /= 2;
						}
					
						iValue *= 1000;

						pNearestEnemyCity = GC.getMapINLINE().findCity(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), NO_PLAYER, NO_TEAM, false, false, getTeam());

						if (pNearestEnemyCity != NULL)
						{
							int iDistance = plotDistance(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), pNearestEnemyCity->getX_INLINE(), pNearestEnemyCity->getY_INLINE());
							if (iDistance > airRange())
							{
								iValue /= 10 * (2 + airRange());
							}
							else
							{
								iValue /= 2 + iDistance;
							}
						}
						
						int iAttackAirCount = pLoopPlot->plotCount(PUF_canAirAttack, -1, -1, NO_PLAYER, getTeam());
						iAttackAirCount += 2 * pLoopPlot->plotCount(PUF_isUnitAIType, UNITAI_ICBM, -1, NO_PLAYER, getTeam());
						if (atPlot(pLoopPlot))
						{
							iAttackAirCount += canAirAttack() ? -1 : 0;
							iAttackAirCount += (nukeRange() >= 0) ? -2 : 0;
						}
						
						
						if (iAttackAirCount <= iDefenders)
						{
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		if (!atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_airDefensiveCity()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	int iValue;
	int iBestValue;
	int iLoop;

	FAssert(getDomainType() == DOMAIN_AIR);
	FAssert(canAirDefend());

	if (canAirDefend())
	{
		pCity = plot()->getPlotCity();

		if (pCity != NULL)
		{
			if (pCity->getOwnerINLINE() == getOwnerINLINE())
			{
				if (!(pCity->AI_isAirDefended(-1)))
				{
					getGroup()->pushMission(MISSION_AIRPATROL);
					return true;
				}
			}
		}
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (canAirDefend(pLoopCity->plot()))
		{
			if (!(pLoopCity->AI_isAirDefended()))
			{
				if (!atPlot(pLoopCity->plot()) && canMoveInto(pLoopCity->plot()))
				{
					iValue = pLoopCity->getPopulation() + pLoopCity->AI_cityThreat();

					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = pLoopCity->plot();
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_airCarrier()
{
	PROFILE_FUNC();

	CvUnit* pLoopUnit;
	CvUnit* pBestUnit;
	int iValue;
	int iBestValue;
	int iLoop;

	if (getCargo() > 0)
	{
		return false;
	}

	if (isCargo())
	{
		if (canAirDefend())
		{
			getGroup()->pushMission(MISSION_AIRPATROL);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
	}

	iBestValue = 0;
	pBestUnit = NULL;

	for(pLoopUnit = GET_PLAYER(getOwnerINLINE()).firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = GET_PLAYER(getOwnerINLINE()).nextUnit(&iLoop))
	{
		if (canLoadUnit(pLoopUnit, pLoopUnit->plot()))
		{
			iValue = 10;

			if (!(pLoopUnit->plot()->isCity()))
			{
				iValue += 20;
			}

			if (pLoopUnit->plot()->isOwned())
			{
				if (isEnemy(pLoopUnit->plot()->getTeam(), pLoopUnit->plot()))
				{
					iValue += 20;
				}
			}
			else
			{
				iValue += 10;
			}

			iValue /= (pLoopUnit->getCargo() + 1);

			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				pBestUnit = pLoopUnit;
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			setTransportUnit(pBestUnit); // XXX is this dangerous (not pushing a mission...) XXX air units?
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestUnit->getX_INLINE(), pBestUnit->getY_INLINE());
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_missileLoad(UnitAITypes eTargetUnitAI, int iMaxOwnUnitAI, bool bStealthOnly)
{
	PROFILE_FUNC();

	CvUnit* pBestUnit = NULL;
	int iBestValue = 0;
	int iLoop;
	CvUnit* pLoopUnit;
	for(pLoopUnit = GET_PLAYER(getOwnerINLINE()).firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = GET_PLAYER(getOwnerINLINE()).nextUnit(&iLoop))
	{
		if (!bStealthOnly || pLoopUnit->getInvisibleType() != NO_INVISIBLE)
		{
			if (pLoopUnit->AI_getUnitAIType() == eTargetUnitAI)
			{
				if ((iMaxOwnUnitAI == -1) || (pLoopUnit->getUnitAICargo(AI_getUnitAIType()) <= iMaxOwnUnitAI))
				{
					if (canLoadUnit(pLoopUnit, pLoopUnit->plot()))
					{
						int iValue = 100;
						
						iValue += GC.getGame().getSorenRandNum(100, "AI missile load");

						iValue *= 1 + pLoopUnit->getCargo();

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestUnit = pLoopUnit;
						}
					}
				}
			}
		}
	}

	if (pBestUnit != NULL)
	{
		if (atPlot(pBestUnit->plot()))
		{
			setTransportUnit(pBestUnit); // XXX is this dangerous (not pushing a mission...) XXX air units?
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestUnit->getX_INLINE(), pBestUnit->getY_INLINE());
			setTransportUnit(pBestUnit);
			return true;
		}
	}

	return false;	
	
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_airStrike()
{
	PROFILE_FUNC();

	CvUnit* pDefender;
	CvUnit* pInterceptor;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iDamage;
	int iPotentialAttackers;
	int iInterceptProb;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	iSearchRange = airRange();

	iBestValue = (isSuicide() && m_pUnitInfo->getProductionCost() > 0) ? (5 * m_pUnitInfo->getProductionCost()) / 6 : 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (canMoveInto(pLoopPlot, true))
				{
					iValue = 0;
					iPotentialAttackers = GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pLoopPlot);
					if (pLoopPlot->isCity())
					{
						iPotentialAttackers += GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_ASSAULT, getGroup(), 1) * 2;
					}
					if (pLoopPlot->isWater() || (iPotentialAttackers > 0) || pLoopPlot->isAdjacentTeam(getTeam()))
					{
						pDefender = pLoopPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), this, true);

						FAssert(pDefender != NULL);
						FAssert(pDefender->canDefend());

						// XXX factor in air defenses...

						iDamage = airCombatDamage(pDefender);

						iValue = std::max(0, (std::min((pDefender->getDamage() + iDamage), airCombatLimit()) - pDefender->getDamage()));

						iValue += ((((iDamage * collateralDamage()) / 100) * std::min((pLoopPlot->getNumVisibleEnemyDefenders(this) - 1), collateralDamageMaxUnits())) / 2);

						iValue *= (3 + iPotentialAttackers);
						iValue /= 4;

						pInterceptor = bestInterceptor(pLoopPlot);

						if (pInterceptor != NULL)
						{
							iInterceptProb = isSuicide() ? 100 : pInterceptor->currInterceptionProbability();

							iInterceptProb *= std::max(0, (100 - evasionProbability()));
							iInterceptProb /= 100;

							iValue *= std::max(0, 100 - iInterceptProb / 2);
							iValue /= 100;
						}
						
						if (pLoopPlot->isWater())
						{
							iValue *= 3;
						}

						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = pLoopPlot;
							FAssert(!atPlot(pBestPlot));
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}

bool CvUnitAI::AI_airBombPlots()
{
	PROFILE_FUNC();

	CvUnit* pInterceptor;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iInterceptProb;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	iSearchRange = airRange();

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (!pLoopPlot->isCity() && pLoopPlot->isOwned() && pLoopPlot != plot())
				{
					if (canAirBombAt(plot(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE()))
					{
						iValue = 0;

						if (pLoopPlot->getBonusType(pLoopPlot->getTeam()) != NO_BONUS)
						{
							iValue += AI_pillageValue(pLoopPlot, 15);

							iValue += GC.getGameINLINE().getSorenRandNum(10, "AI Air Bomb");
						}
						else if (isSuicide())
						{
							//This should only be reached when the unit is desperate to die
							iValue += AI_pillageValue(pLoopPlot);
							// Guided missiles lean towards destroying resource-producing tiles as opposed to improvements like Towns
							if (pLoopPlot->getBonusType(pLoopPlot->getTeam()) != NO_BONUS)
							{
								//and even more so if it's a resource
								iValue += GET_PLAYER(pLoopPlot->getOwnerINLINE()).AI_bonusVal(pLoopPlot->getBonusType(pLoopPlot->getTeam()));
							}
						}

						if (iValue > 0)
						{

							pInterceptor = bestInterceptor(pLoopPlot);

							if (pInterceptor != NULL)
							{
								iInterceptProb = isSuicide() ? 100 : pInterceptor->currInterceptionProbability();

								iInterceptProb *= std::max(0, (100 - evasionProbability()));
								iInterceptProb /= 100;

								iValue *= std::max(0, 100 - iInterceptProb / 2);
								iValue /= 100;
							}

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopPlot;
								FAssert(!atPlot(pBestPlot));
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRBOMB, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}	


bool CvUnitAI::AI_airBombDefenses()
{
	PROFILE_FUNC();

	CvCity* pCity;
	CvUnit* pInterceptor;
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPotentialAttackers;
	int iInterceptProb;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	iSearchRange = airRange();

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot	= plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				pCity = pLoopPlot->getPlotCity();
				if (pCity != NULL)
				{
					iValue = 0;

					if (canAirBombAt(plot(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE()))
					{
						iPotentialAttackers = GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pLoopPlot);
						iPotentialAttackers += std::max(0, GET_PLAYER(getOwnerINLINE()).AI_plotTargetMissionAIs(pCity->plot(), NO_MISSIONAI, getGroup(), 2) - 4);

						if (iPotentialAttackers > 1)
						{
							iValue += std::max(0, (std::min((pCity->getDefenseDamage() + airBombCurrRate()), GC.getMAX_CITY_DEFENSE_DAMAGE()) - pCity->getDefenseDamage()));

							iValue *= 4 + iPotentialAttackers;

							if (pCity->AI_isDanger())
							{
								iValue *= 2;
							}

							if (pCity == pCity->area()->getTargetCity(getOwnerINLINE()))
							{
								iValue *= 2;
							}
						}
						
						if (iValue > 0)
						{
							pInterceptor = bestInterceptor(pLoopPlot);

							if (pInterceptor != NULL)
							{
								iInterceptProb = isSuicide() ? 100 : pInterceptor->currInterceptionProbability();

								iInterceptProb *= std::max(0, (100 - evasionProbability()));
								iInterceptProb /= 100;

								iValue *= std::max(0, 100 - iInterceptProb / 2);
								iValue /= 100;
							}

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopPlot;
								FAssert(!atPlot(pBestPlot));
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_AIRBOMB, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;	
	
}

bool CvUnitAI::AI_exploreAir()
{
	PROFILE_FUNC();
	
	CvPlayer& kPlayer = GET_PLAYER(getOwnerINLINE());
	int iLoop;
	CvCity* pLoopCity;
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	
	for (int iI = 0; iI < MAX_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive() && !GET_PLAYER((PlayerTypes)iI).isBarbarian())
		{
			if (GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
			{
				for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
				{
					if (!pLoopCity->isVisible(getTeam(), false))
					{
						if (canReconAt(plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
						{
							int iValue = 1 + GC.getGame().getSorenRandNum(15, "AI explore air");
							if (isEnemy(GET_PLAYER((PlayerTypes)iI).getTeam()))
							{
								iValue += 10;
								iValue += std::min(10,  pLoopCity->area()->getNumAIUnits(getOwnerINLINE(), UNITAI_ATTACK_CITY));
								iValue += 10 * kPlayer.AI_plotTargetMissionAIs(pLoopCity->plot(), MISSIONAI_ASSAULT);
							}
							
							iValue *= plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE());
							
							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopCity->plot();								
							}
						}
					}
				}
			}
		}
	}
	
	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_RECON, pBestPlot->getX(), pBestPlot->getY());
		return true;
	}
	
	return false;	
}


// Returns true if a mission was pushed...
bool CvUnitAI::AI_nuke()
{
	PROFILE_FUNC();

	CvCity* pLoopCity;
	CvCity* pBestCity;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;

	pBestCity = NULL;

	iBestValue = 0;

	for (iI = 0; iI < MAX_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive() && !GET_PLAYER((PlayerTypes)iI).isBarbarian())
		{
			if (isEnemy(GET_PLAYER((PlayerTypes)iI).getTeam()))
			{
				if (GET_PLAYER(getOwnerINLINE()).AI_getAttitude((PlayerTypes)iI) == ATTITUDE_FURIOUS)
				{
					for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
					{
						if (canNukeAt(plot(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()))
						{
							iValue = AI_nukeValue(pLoopCity);

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestCity = pLoopCity;
								FAssert(pBestCity->getTeam() != getTeam());
							}
						}
					}
				}
			}
		}
	}

	if (pBestCity != NULL)
	{
		getGroup()->pushMission(MISSION_NUKE, pBestCity->getX_INLINE(), pBestCity->getY_INLINE());
		return true;
	}

	return false;
}

bool CvUnitAI::AI_nukeRange(int iRange)
{
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	for (int iDX = -(iRange); iDX <= iRange; iDX++)
	{
		for (int iDY = -(iRange); iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			
			if (pLoopPlot != NULL)
			{
				if (canNukeAt(plot(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE()))
				{
					int iValue = -99;
					
					for (int iDX2 = -(nukeRange()); iDX2 <= nukeRange(); iDX2++)
					{
						for (int iDY2 = -(nukeRange()); iDY2 <= nukeRange(); iDY2++)
						{
							CvPlot* pLoopPlot2 = plotXY(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), iDX2, iDY2);

							if (pLoopPlot2 != NULL)
							{
								int iEnemyCount = 0;
								int iTeamCount = 0;
								int iNeutralCount = 0;
								int iDamagedEnemyCount = 0;
								
								CLLNode<IDInfo>* pUnitNode;
								CvUnit* pLoopUnit;
								pUnitNode = pLoopPlot2->headUnitNode();
								while (pUnitNode != NULL)
								{
									pLoopUnit = ::getUnit(pUnitNode->m_data);
									pUnitNode = pLoopPlot2->nextUnitNode(pUnitNode);
									
									if (!pLoopUnit->isNukeImmune())
									{
										if (pLoopUnit->getTeam() == getTeam())
										{
											iTeamCount++;
										}
										else if (!pLoopUnit->isInvisible(getTeam(), false))
										{
											if (isEnemy(pLoopUnit->getTeam()))
											{
												iEnemyCount++;
												if (pLoopUnit->getDamage() * 2 > pLoopUnit->maxHitPoints())
												{
													iDamagedEnemyCount++;
												}
											}
											else
											{
												iNeutralCount++;
											}
										}
									}
								}
								
								iValue += (iEnemyCount + iDamagedEnemyCount) * (pLoopPlot2->isWater() ? 25 : 12);
								iValue -= iTeamCount * 15;
								iValue -= iNeutralCount * 20;
								
								
								int iMultiplier = 1;
								if (pLoopPlot2->getTeam() == getTeam())
								{
									iMultiplier = -2;
								}
								else if (isEnemy(pLoopPlot2->getTeam()))
								{
									iMultiplier = 1;
								}
								else if (!pLoopPlot2->isOwned())
								{
									iMultiplier = 0;
								}
								else
								{
									iMultiplier = -10;
								}
								
								if (pLoopPlot2->getImprovementType() != NO_IMPROVEMENT)
								{
									iValue += iMultiplier * 10;
								}

								if (pLoopPlot2->getBonusType() != NO_BONUS)
								{
									iValue += iMultiplier * 20;
								}
								
								if (pLoopPlot2->isCity())
								{
									iValue += std::max(0, iMultiplier * (-20 + 15 * pLoopPlot2->getPlotCity()->getPopulation()));
								}
							}
						}
					}
					
					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = pLoopPlot;
					}
				}
			}
		}
	}
	
	if (pBestPlot != NULL)
	{
		getGroup()->pushMission(MISSION_NUKE, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}
	
	return false;
}

bool CvUnitAI::AI_trade(int iValueThreshold)
{
	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvPlot* pBestTradePlot;

	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;


	iBestValue = 0;
	pBestPlot = NULL;
	pBestTradePlot = NULL;

	for (iI = 0; iI < MAX_PLAYERS; iI++)
	{
		if (GET_PLAYER((PlayerTypes)iI).isAlive())
		{
			for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
			{
				if (AI_plotValid(pLoopCity->plot()))
				{
                    if (getTeam() != pLoopCity->getTeam())
				    {
                        iValue = getTradeGold(pLoopCity->plot());

                        if ((iValue >= iValueThreshold) && canTrade(pLoopCity->plot(), true))
                        {
                            if (!(pLoopCity->plot()->isVisibleEnemyUnit(this)))
                            {
                                if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
                                {
                                    FAssert(iPathTurns > 0);

                                    iValue /= (4 + iPathTurns);

                                    if (iValue > iBestValue)
                                    {
                                        iBestValue = iValue;
                                        pBestPlot = getPathEndTurnPlot();
                                        pBestTradePlot = pLoopCity->plot();
                                    }
                                }

                            }
                        }
				    }
				}
			}
		}
	}

	if ((pBestPlot != NULL) && (pBestTradePlot != NULL))
	{
		if (atPlot(pBestTradePlot))
		{
			PAEAILogGreatReason(this, "lohnendste Stadt, mindestens %d Gold verlangt", iValueThreshold);
			getGroup()->pushMission(MISSION_TRADE);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_infiltrate()
{
	CvCity* pLoopCity;
	CvPlot* pBestPlot;

	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;
	int iI;

	iBestValue = 0;
	pBestPlot = NULL;
	
	if (canInfiltrate(plot()))
	{
		getGroup()->pushMission(MISSION_INFILTRATE);
		return true;
	}
	
	for (iI = 0; iI < MAX_PLAYERS; iI++)
	{
		if ((GET_PLAYER((PlayerTypes)iI).isAlive()) && GET_PLAYER((PlayerTypes)iI).getTeam() != getTeam())
		{
			for (pLoopCity = GET_PLAYER((PlayerTypes)iI).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER((PlayerTypes)iI).nextCity(&iLoop))
			{
				if (canInfiltrate(pLoopCity->plot()))
				{
					iValue = getEspionagePoints(pLoopCity->plot());
					
					if (iValue > 0)
					{
						if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
						{
							FAssert(iPathTurns > 0);
							
							if (getPathLastNode()->m_iData1 == 0)
							{
								iPathTurns++;
							}

							iValue /= 1 + iPathTurns;

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestPlot = pLoopCity->plot();
							}
						}
					}
				}
			}
		}
	}

	if ((pBestPlot != NULL))
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_INFILTRATE);
			return true;
		}
		else
		{
			FAssert(!atPlot(pBestPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			getGroup()->pushMission(MISSION_INFILTRATE, -1, -1, 0, (getGroup()->getLengthMissionQueue() > 0));
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_reconSpy(int iRange)
{
	PROFILE_FUNC();
	CvPlot* pLoopPlot;
	int iX, iY;
	
	CvPlot* pBestPlot = NULL;
	CvPlot* pBestTargetPlot = NULL;
	int iBestValue = 0;
	
	int iSearchRange = AI_searchRange(iRange);

	for (iX = -iSearchRange; iX <= iSearchRange; iX++)
	{
		for (iY = -iSearchRange; iY <= iSearchRange; iY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iX, iY);
			int iDistance = stepDistance(0, 0, iX, iY);
			if ((iDistance > 0) && (pLoopPlot != NULL) && AI_plotValid(pLoopPlot))
			{
				int iValue = 0;
				if (pLoopPlot->getPlotCity() != NULL)
				{
					iValue += GC.getGameINLINE().getSorenRandNum(4000, "AI Spy Scout City");
				}
				
				if (pLoopPlot->getBonusType(getTeam()) != NO_BONUS)
				{
					iValue += GC.getGameINLINE().getSorenRandNum(1000, "AI Spy Recon Bonus");
				}
				
				for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
				{
					CvPlot* pAdjacentPlot = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), ((DirectionTypes)iI));

					if (pAdjacentPlot != NULL)
					{
						if (!pAdjacentPlot->isRevealed(getTeam(), false))
						{
							iValue += 500;
						}
						else if (!pAdjacentPlot->isVisible(getTeam(), false))
						{
							iValue += 200;
						}
					}
				}


				if (iValue > 0)
				{
					int iPathTurns;
					if (generatePath(pLoopPlot, 0, true, &iPathTurns))
					{
						if (iPathTurns <= iRange)
						{
							// don't give each and every plot in range a value before generating the patch (performance hit)
							iValue += GC.getGameINLINE().getSorenRandNum(250, "AI Spy Scout Best Plot");

							iValue *= iDistance;

							/* Can no longer perform missions after having moved
							if (getPathLastNode()->m_iData2 == 1)
							{
								if (getPathLastNode()->m_iData1 > 0)
								{
									//Prefer to move and have movement remaining to perform a kill action.
									iValue *= 2;
								}
							} */

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								pBestTargetPlot = getPathEndTurnPlot();
								pBestPlot = pLoopPlot;
							}
						}
					}
				}
			}
		}
	}
	
	if ((pBestPlot != NULL) && (pBestTargetPlot != NULL))
	{
		if (atPlot(pBestTargetPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestTargetPlot->getX_INLINE(), pBestTargetPlot->getY_INLINE());			
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
	}
	
	return false;
}

int CvUnitAI::AI_getEspionageTargetValue(CvPlot* pPlot, int iMaxPath)
{
	CvTeamAI& kTeam = GET_TEAM(getTeam());
	int iValue = 0;

	if (pPlot->isOwned() && pPlot->getTeam() != getTeam() && !GET_TEAM(getTeam()).isVassal(pPlot->getTeam()))
	{
		if (AI_plotValid(pPlot))
		{
			if (pPlot->isCity())
			{
				iValue += 10;
				int iRand = GC.getGame().getSorenRandNum(8, "AI spy choose city");
				iValue += iRand * iRand;
			}
			else
			{
				BonusTypes eBonus = pPlot->getNonObsoleteBonusType(getTeam());
				if (eBonus != NO_BONUS)
				{
					iValue += GET_PLAYER(pPlot->getOwnerINLINE()).AI_baseBonusVal(eBonus) - 10;
				}
			}

			int iPathTurns;
			if (generatePath(pPlot, 0, true, &iPathTurns))
			{
				if (iPathTurns <= iMaxPath)
				{
					if (kTeam.AI_getWarPlan(pPlot->getTeam()) == NO_WARPLAN)
					{
						iValue *= 1;
					}
					else if (kTeam.AI_isSneakAttackPreparing(pPlot->getTeam()))
					{
						iValue *= (pPlot->isCity()) ? 15 : 10;						
					}
					else
					{
						iValue *= 3;
					}
				}
			}
		}
	}

	return iValue;
}


bool CvUnitAI::AI_cityOffenseSpy(int iMaxPath)
{
	int iBestValue = 0;
	CvPlot* pBestPlot = NULL;

	for (int iPlayer = 0; iPlayer < MAX_CIV_PLAYERS; ++iPlayer)
	{
		CvPlayer& kLoopPlayer = GET_PLAYER((PlayerTypes)iPlayer);
		if (kLoopPlayer.isAlive() && kLoopPlayer.getTeam() != getTeam() && !GET_TEAM(getTeam()).isVassal(kLoopPlayer.getTeam()))
		{
			int iLoop;
			for (CvCity* pLoopCity = kLoopPlayer.firstCity(&iLoop); NULL != pLoopCity; pLoopCity = kLoopPlayer.nextCity(&iLoop))
			{
				if (pLoopCity->area() == area())
				{
					CvPlot* pLoopPlot = pLoopCity->plot();
					if (AI_plotValid(pLoopPlot))
					{
						int iValue = AI_getEspionageTargetValue(pLoopPlot, iMaxPath);
						if (iValue > iBestValue)
						{
							iBestValue = iValue;
							pBestPlot = pLoopPlot;								
						}
					}
				}
			}
		}
	}
	
	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());			
			getGroup()->pushMission(MISSION_SKIP);
		}
		return true;
	}
	
	return false;
}

bool CvUnitAI::AI_bonusOffenseSpy(int iRange)
{
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;

	int iSearchRange = AI_searchRange(iRange);

	for (int iX = -iSearchRange; iX <= iSearchRange; iX++)
	{
		for (int iY = -iSearchRange; iY <= iSearchRange; iY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iX, iY);

			if (NULL != pLoopPlot && pLoopPlot->getBonusType(getTeam()) != NO_BONUS)
			{
				int iValue = AI_getEspionageTargetValue(pLoopPlot, iRange);
				if (iValue > iBestValue)
				{
					iBestValue = iValue;
					pBestPlot = pLoopPlot;								
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());			
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
	}

	return false;
}

//Returns true if the spy performs espionage.
bool CvUnitAI::AI_espionageSpy()
{
	if (!canEspionage(plot()))
	{
		return false;
	}
	
	EspionageMissionTypes eBestMission = NO_ESPIONAGEMISSION;
	CvPlot* pTargetPlot = NULL;
	PlayerTypes eTargetPlayer = NO_PLAYER;
	int iExtraData = -1;
	
	eBestMission = GET_PLAYER(getOwnerINLINE()).AI_bestPlotEspionage(plot(), eTargetPlayer, pTargetPlot, iExtraData);
	if (NO_ESPIONAGEMISSION == eBestMission)
	{
		return false;
	}

	if (!GET_PLAYER(getOwnerINLINE()).canDoEspionageMission(eBestMission, eTargetPlayer, pTargetPlot, iExtraData, this))
	{
		return false;
	}
	
	if (!espionage(eBestMission, iExtraData))
	{
		return false;
	}
	
	return true;
}

bool CvUnitAI::AI_moveToStagingCity()
{
	CvCity* pLoopCity;
	CvPlot* pBestPlot;

	int iPathTurns;
	int iValue;
	int iBestValue;
	int iLoop;

	iBestValue = 0;
	pBestPlot = NULL;
	CvCity* pBestCity = NULL; // 7.23
	
	int iWarCount = 0;
	TeamTypes eTargetTeam = NO_TEAM;
	CvTeam& kTeam = GET_TEAM(getTeam());
	for (int iI = 0; iI < MAX_TEAMS; iI++)
	{
		if ((iI != getTeam()) && GET_TEAM((TeamTypes)iI).isAlive())
		{
			if (kTeam.AI_isSneakAttackPreparing((TeamTypes)iI))
			{
				eTargetTeam = (TeamTypes)iI;
				iWarCount++;
			}			
		}		
	}
	if (iWarCount > 1)
	{
		eTargetTeam = NO_TEAM;
	}
	

	for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
	{
		if (AI_plotValid(pLoopCity->plot()))
		{
			iValue = pLoopCity->AI_cityThreat();
			if (iValue > 0)
			{
				if (generatePath(pLoopCity->plot(), 0, true, &iPathTurns))
				{
					iValue *= 1000;
					iValue /= (5 + iPathTurns);
					if ((pLoopCity->plot() != plot()) && pLoopCity->isVisible(eTargetTeam, false))
					{
						iValue /= 2;
					}

					if (iValue > iBestValue)
					{
						iBestValue = iValue;
						pBestPlot = getPathEndTurnPlot();
						pBestCity = pLoopCity; // 7.23
					}
				}
			}
		}
	}

	// 7.23 waere die Sammelstadt mit der Gruppe voll, auf dem Sammelfeld daneben warten
	// Perinthos: 17 bis 21 Einheiten bei Platz fuer 5 bis 8 von T140 bis T179, die Stadt verlor Nahrung und Einwohner
	if (pBestCity != NULL && !isHuman())
	{
		int iGroupMilitary = 0;
		for (CLLNode<IDInfo>* pNode = getGroup()->headUnitNode(); pNode != NULL; pNode = getGroup()->nextUnitNode(pNode))
		{
			CvUnit* pGroupUnit = ::getUnit(pNode->m_data);
			if (pGroupUnit != NULL && pGroupUnit->isMilitaryHappiness())
			{
				iGroupMilitary++;
			}
		}
		bool bInCity = atPlot(pBestCity->plot());
		CvPlot* pGather = PAECityGatherPlot(pBestCity);
		if (iGroupMilitary > 0 && pGather != pBestCity->plot() && PAECitySupplyCheckTurn(pBestCity) && PAECitySupplyUnits(pBestCity) + (bInCity ? 0 : iGroupMilitary) > PAECitySupplyLimit(pBestCity))
		{
			if (atPlot(pGather))
			{
				getGroup()->pushMission(MISSION_SKIP);
				return true;
			}
			if (generatePath(pGather, 0, true))
			{
				getGroup()->pushMission(MISSION_MOVE_TO, getPathEndTurnPlot()->getX_INLINE(), getPathEndTurnPlot()->getY_INLINE());
				return true;
			}
		}
	}

	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
			return true;
		}
	}

	return false;
}

bool CvUnitAI::AI_seaRetreatFromCityDanger()
{
	if (plot()->isCity(true) && GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2)) //prioritize getting outta there
	{
		if (AI_anyAttack(2, 40))
		{
			return true;
		}

		if (AI_anyAttack(4, 50))
		{
			return true;
		}

		if (AI_retreatToCity())
		{
			return true;
		}

		if (AI_safety())
		{
			return true;
		}
	}
	return false;
}

bool CvUnitAI::AI_airRetreatFromCityDanger()
{
	if (plot()->isCity(true))
	{
		CvCity* pCity = plot()->getPlotCity();
		if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(plot(), 2) || (pCity != NULL && !pCity->AI_isDefended()))
		{
			if (AI_airOffensiveCity())
			{
				return true;
			}

			if (canAirDefend() && AI_airDefensiveCity())
			{
				return true;
			}
		}
	}
	return false;
}

bool CvUnitAI::AI_airAttackDamagedSkip()
{
	if (getDamage() == 0)
	{
		return false;
	}

	bool bSkip = (currHitPoints() * 100 / maxHitPoints() < 40);
	if (!bSkip)
	{
		int iSearchRange = airRange();
		bool bSkiesClear = true;
		for (int iDX = -iSearchRange; iDX <= iSearchRange && bSkiesClear; iDX++)
		{
			for (int iDY = -iSearchRange; iDY <= iSearchRange && bSkiesClear; iDY++)
			{
				CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);	
				if (pLoopPlot != NULL)
				{
					if (bestInterceptor(pLoopPlot) != NULL)
					{
						bSkiesClear = false;
						break;
					}
				}
			}
		}
		bSkip = !bSkiesClear;
	}

	if (bSkip)
	{
		getGroup()->pushMission(MISSION_SKIP);
		return true;
	}

	return false;
}


// Returns true if a mission was pushed or we should wait for another unit to bombard...
bool CvUnitAI::AI_followBombard()
{
	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	CvPlot* pAdjacentPlot1;
	CvPlot* pAdjacentPlot2;
	int iI, iJ;

	if (canBombard(plot()))
	{
		getGroup()->pushMission(MISSION_BOMBARD);
		return true;
	}

	if (getDomainType() == DOMAIN_LAND)
	{
		for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
		{
			pAdjacentPlot1 = plotDirection(getX_INLINE(), getY_INLINE(), ((DirectionTypes)iI));

			if (pAdjacentPlot1 != NULL)
			{
				if (pAdjacentPlot1->isCity())
				{
					if (AI_potentialEnemy(pAdjacentPlot1->getTeam(), pAdjacentPlot1))
					{
						for (iJ = 0; iJ < NUM_DIRECTION_TYPES; iJ++)
						{
							pAdjacentPlot2 = plotDirection(pAdjacentPlot1->getX_INLINE(), pAdjacentPlot1->getY_INLINE(), ((DirectionTypes)iJ));

							if (pAdjacentPlot2 != NULL)
							{
								pUnitNode = pAdjacentPlot2->headUnitNode();

								while (pUnitNode != NULL)
								{
									pLoopUnit = ::getUnit(pUnitNode->m_data);
									pUnitNode = pAdjacentPlot2->nextUnitNode(pUnitNode);

									if (pLoopUnit->getOwnerINLINE() == getOwnerINLINE())
									{
										if (pLoopUnit->canBombard(pAdjacentPlot2))
										{
											if (pLoopUnit->isGroupHead())
											{
												if (pLoopUnit->getGroup() != getGroup())
												{
													if (pLoopUnit->getGroup()->readyToMove())
													{
														return true;
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
	}

	return false;
}


// Returns true if the unit has found a potential enemy...
bool CvUnitAI::AI_potentialEnemy(TeamTypes eTeam, const CvPlot* pPlot)
{
	if (getGroup()->AI_isDeclareWar(pPlot))
	{
		return isPotentialEnemy(eTeam, pPlot);
	}
	else
	{
		return isEnemy(eTeam, pPlot);
	}
}


// Returns true if this plot needs some defense...
bool CvUnitAI::AI_defendPlot(CvPlot* pPlot)
{
	CvCity* pCity;

	if (!canDefend(pPlot))
	{
		return false;
	}

	pCity = pPlot->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getOwnerINLINE() == getOwnerINLINE())
		{
			if (pCity->AI_isDanger())
			{
				return true;
			}
		}
	}
	else
	{
		if (pPlot->plotCount(PUF_canDefendGroupHead, -1, -1, getOwnerINLINE()) <= ((atPlot(pPlot)) ? 1 : 0))
		{
			if (pPlot->plotCount(PUF_cannotDefend, -1, -1, getOwnerINLINE()) > 0)
			{
				return true;
			}

//			if (pPlot->defenseModifier(getTeam(), false) >= 50 && pPlot->isRoute() && pPlot->getTeam() == getTeam())
//			{
//				return true;
//			}
		}
	}

	return false;
}


int CvUnitAI::AI_pillageValue(CvPlot* pPlot, int iBonusValueThreshold)
{
	CvPlot* pAdjacentPlot;
	ImprovementTypes eImprovement;
	BonusTypes eNonObsoleteBonus;
	int iValue;
	int iTempValue;
	int iBonusValue;
	int iI;

	FAssert(canPillage(pPlot) || canAirBombAt(plot(), pPlot->getX_INLINE(), pPlot->getY_INLINE()) || (getGroup()->getCargo() > 0));

	if (!(pPlot->isOwned()))
	{
		return 0;
	}
	
	iBonusValue = 0;
	eNonObsoleteBonus = pPlot->getNonObsoleteBonusType(pPlot->getTeam());
	if (eNonObsoleteBonus != NO_BONUS)
	{
		iBonusValue = (GET_PLAYER(pPlot->getOwnerINLINE()).AI_bonusVal(eNonObsoleteBonus));
	}
	
	if (iBonusValueThreshold > 0)
	{
		if (eNonObsoleteBonus == NO_BONUS)
		{
			return 0;
		}
		else if (iBonusValue < iBonusValueThreshold)
		{
			return 0;
		}
	}

	iValue = 0;

	if (getDomainType() != DOMAIN_AIR)
	{
		if (pPlot->isRoute())
		{
			iValue++;
			if (eNonObsoleteBonus != NO_BONUS)
			{
				iValue += iBonusValue * 4;
			}

			for (iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
			{
				pAdjacentPlot = plotDirection(getX_INLINE(), getY_INLINE(), ((DirectionTypes)iI));

				if (pAdjacentPlot != NULL && pAdjacentPlot->getTeam() == pPlot->getTeam())
				{
					if (pAdjacentPlot->isCity())
					{
						iValue += 10;
					}

					if (!(pAdjacentPlot->isRoute()))
					{
						if (!(pAdjacentPlot->isWater()) && !(pAdjacentPlot->isImpassable()))
						{
							iValue += 2;
						}
					}
				}
			}
		}
	}

	if (pPlot->getImprovementDuration() > ((pPlot->isWater()) ? 20 : 5))
	{
		eImprovement = pPlot->getImprovementType();
	}
	else
	{
		eImprovement = pPlot->getRevealedImprovementType(getTeam(), false);
	}

	if (eImprovement != NO_IMPROVEMENT)
	{
		if (pPlot->getWorkingCity() != NULL)
		{
			iValue += (pPlot->calculateImprovementYieldChange(eImprovement, YIELD_FOOD, pPlot->getOwnerINLINE()) * 5);
			iValue += (pPlot->calculateImprovementYieldChange(eImprovement, YIELD_PRODUCTION, pPlot->getOwnerINLINE()) * 4);
			iValue += (pPlot->calculateImprovementYieldChange(eImprovement, YIELD_COMMERCE, pPlot->getOwnerINLINE()) * 3);
		}

		if (getDomainType() != DOMAIN_AIR)
		{
			iValue += GC.getImprovementInfo(eImprovement).getPillageGold();
		}

		if (eNonObsoleteBonus != NO_BONUS)
		{
			if (GC.getImprovementInfo(eImprovement).isImprovementBonusTrade(eNonObsoleteBonus))
			{
				iTempValue = iBonusValue * 4;

				if (pPlot->isConnectedToCapital() && (pPlot->getPlotGroupConnectedBonus(pPlot->getOwnerINLINE(), eNonObsoleteBonus) == 1))
				{
					iTempValue *= 2;
				}

				iValue += iTempValue;
			}
		}
	}

	return iValue;
}


int CvUnitAI::AI_nukeValue(CvCity* pCity)
{
	PROFILE_FUNC();
	FAssertMsg(pCity != NULL, "City is not assigned a valid value");

	for (int iI = 0; iI < MAX_TEAMS; iI++)
	{
		CvTeam& kLoopTeam = GET_TEAM((TeamTypes)iI);
		if (kLoopTeam.isAlive() && !isEnemy((TeamTypes)iI))
		{
			if (isNukeVictim(pCity->plot(), ((TeamTypes)iI)))
			{
				// Don't start wars with neutrals
				return 0;
			}
		}
	}

	int iValue = 1;

	iValue += GC.getGameINLINE().getSorenRandNum((pCity->getPopulation() + 1), "AI Nuke City Value");
	iValue += std::max(0, pCity->getPopulation() - 10);

	iValue += ((pCity->getPopulation() * (100 + pCity->calculateCulturePercent(pCity->getOwnerINLINE()))) / 100);

	iValue += -(GET_PLAYER(getOwnerINLINE()).AI_getAttitudeVal(pCity->getOwnerINLINE()) / 3);

	for (int iDX = -(nukeRange()); iDX <= nukeRange(); iDX++)
	{
		for (int iDY = -(nukeRange()); iDY <= nukeRange(); iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pCity->getX_INLINE(), pCity->getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (pLoopPlot->getImprovementType() != NO_IMPROVEMENT)
				{
					iValue++;
				}

				if (pLoopPlot->getBonusType() != NO_BONUS)
				{
					iValue++;
				}
			}
		}
	}
	
	if (!(pCity->isEverOwned(getOwnerINLINE())))
	{
		iValue *= 3;
		iValue /= 2;
	}
	
	if (!GET_TEAM(pCity->getTeam()).isAVassal())
	{
		iValue *= 2;
	}
	
	if (pCity->plot()->isVisible(getTeam(), false))
	{
		iValue += 2 * pCity->plot()->getNumVisibleEnemyDefenders(this);
	}
	else
	{
		iValue += 6;
	}

	return iValue;
}


int CvUnitAI::AI_searchRange(int iRange)
{
	if (iRange == 0)
	{
		return 0;
	}

	if (flatMovementCost() || (getDomainType() == DOMAIN_SEA))
	{
		return (iRange * baseMoves());
	}
	else
	{
		return ((iRange + 1) * (baseMoves() + 1));
	}
}


// XXX at some point test the game with and without this function...
bool CvUnitAI::AI_plotValid(CvPlot* pPlot)
{
	PROFILE_FUNC();

	if (m_pUnitInfo->isNoRevealMap() && willRevealByMove(pPlot))
	{
		return false;
	}

	switch (getDomainType())
	{
	case DOMAIN_SEA:
		if (pPlot->isWater() || canMoveAllTerrain())
		{
			return true;
		}
		else if (pPlot->isFriendlyCity(*this, true) && pPlot->isCoastalLand())
		{
			return true;
		}
		break;

	case DOMAIN_AIR:
		FAssert(false);
		break;

	case DOMAIN_LAND:
		if (pPlot->getArea() == getArea() || canMoveAllTerrain())
		{
			return true;
		}
		break;

	case DOMAIN_IMMOBILE:
		FAssert(false);
		break;

	default:
		FAssert(false);
		break;
	}

	return false;
}


int CvUnitAI::AI_finalOddsThreshold(CvPlot* pPlot, int iOddsThreshold)
{
	PROFILE_FUNC();

	CvCity* pCity;

	int iFinalOddsThreshold;

	iFinalOddsThreshold = iOddsThreshold;

	pCity = pPlot->getPlotCity();

	if (pCity != NULL)
	{
		if (pCity->getDefenseDamage() < ((GC.getMAX_CITY_DEFENSE_DAMAGE() * 3) / 4))
		{
			iFinalOddsThreshold += std::max(0, (pCity->getDefenseDamage() - pCity->getLastDefenseDamage() - (GC.getDefineINT("CITY_DEFENSE_DAMAGE_HEAL_RATE") * 2)));
		}
	}

	if (pPlot->getNumVisiblePotentialEnemyDefenders(this) == 1)
	{
		if (pCity != NULL)
		{
			iFinalOddsThreshold *= 2;
			iFinalOddsThreshold /= 3;
		}
		else
		{
			iFinalOddsThreshold *= 7;
			iFinalOddsThreshold /= 8;
		}
	}
	
	if ((getDomainType() == DOMAIN_SEA) && !getGroup()->hasCargo())
	{
		iFinalOddsThreshold *= 3;
		iFinalOddsThreshold /= 2 + getGroup()->getNumUnits();
	}
	else
	{
		iFinalOddsThreshold *= 6;
		iFinalOddsThreshold /= (3 + GET_PLAYER(getOwnerINLINE()).AI_adjacentPotentialAttackers(pPlot, true) + ((stepDistance(getX_INLINE(), getY_INLINE(), pPlot->getX_INLINE(), pPlot->getY_INLINE()) > 1) ? 1 : 0) + ((AI_isCityAIType()) ? 2 : 0));
	}

	return range(iFinalOddsThreshold, 1, 99);
}


int CvUnitAI::AI_stackOfDoomExtra()
{
	return ((AI_getBirthmark() % (1 + GET_PLAYER(getOwnerINLINE()).getCurrentEra())) + 4);
}

bool CvUnitAI::AI_stackAttackCity(int iRange, int iPowerThreshold, bool bFollow)
{
    PROFILE_FUNC();
	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	FAssert(canMove());

	// PAE: KI greift Staedte schon ab 80 % Stapelstaerke an (BTS: 110)
	iPowerThreshold = std::min(iPowerThreshold, 80);

	if (bFollow)
	{
		iSearchRange = 1;
	}
	else
	{
		iSearchRange = AI_searchRange(iRange);
	}

	iBestValue = 0;
	pBestPlot = NULL;

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);

			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot))
				{
					if (pLoopPlot->isCity() || (pLoopPlot->isCity(true) && pLoopPlot->isVisibleEnemyUnit(this)))
					{
						if (AI_potentialEnemy(pLoopPlot->getTeam(), pLoopPlot))
						{
							if (!atPlot(pLoopPlot) && ((bFollow) ? canMoveInto(pLoopPlot, /*bAttack*/ true, /*bDeclareWar*/ true) : (generatePath(pLoopPlot, 0, true, &iPathTurns) && (iPathTurns <= iRange))))
							{
								iValue = getGroup()->AI_compareStacks(pLoopPlot, /*bPotentialEnemy*/ true, /*bCheckCanAttack*/ true, /*bCheckCanMove*/ true);

								if (iValue >= iPowerThreshold)
								{
									if (iValue > iBestValue)
									{
										iBestValue = iValue;
										pBestPlot = ((bFollow) ? pLoopPlot : getPathEndTurnPlot());
										FAssert(!atPlot(pBestPlot));
									}
								}
							}
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), ((bFollow) ? MOVE_DIRECT_ATTACK : 0));
		return true;
	}

	return false;
}

bool CvUnitAI::AI_moveIntoCity(int iRange)
{
    PROFILE_FUNC();

	CvPlot* pLoopPlot;
	CvPlot* pBestPlot;
	int iSearchRange = iRange;
	int iPathTurns;
	int iValue;
	int iBestValue;
	int iDX, iDY;

	FAssert(canMove());

	iBestValue = 0;
	pBestPlot = NULL;
	
	if (plot()->isCity())
	{
	    return false;
	}

	iSearchRange = AI_searchRange(iRange);

	for (iDX = -(iSearchRange); iDX <= iSearchRange; iDX++)
	{
		for (iDY = -(iSearchRange); iDY <= iSearchRange; iDY++)
		{
			pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			
			if (pLoopPlot != NULL)
			{
				if (AI_plotValid(pLoopPlot) && (!isEnemy(pLoopPlot->getTeam(), pLoopPlot)))
				{
					if (pLoopPlot->isCity() || (pLoopPlot->isCity(true)))
					{
                        if (canMoveInto(pLoopPlot, false) && (generatePath(pLoopPlot, 0, true, &iPathTurns) && (iPathTurns <= 1)))
                        {
                            iValue = 1;
                            if (pLoopPlot->getPlotCity() != NULL)
                            {
                                 iValue += pLoopPlot->getPlotCity()->getPopulation();
                            }
                            
                            if (iValue > iBestValue)
                            {
                                iBestValue = iValue;
                                pBestPlot = getPathEndTurnPlot();
                                FAssert(!atPlot(pBestPlot));
                            }
						}
					}
				}
			}
		}
	}

	if (pBestPlot != NULL)
	{
		FAssert(!atPlot(pBestPlot));
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		return true;
	}

	return false;
}

//bolsters the culture of the weakest city.
//returns true if a mission is pushed.
bool CvUnitAI::AI_artistCultureVictoryMove()
{
    bool bGreatWork = false;
    bool bJoin = true;

    if (!GET_PLAYER(getOwnerINLINE()).AI_isDoVictoryStrategy(AI_VICTORY_CULTURE1))
    {
        return false;        
    }
    
    if (GET_PLAYER(getOwnerINLINE()).AI_isDoVictoryStrategy(AI_VICTORY_CULTURE3))
    {
        //Great Work
        bGreatWork = true;
    }
    
	int iCultureCitiesNeeded = GC.getGameINLINE().culturalVictoryNumCultureCities();
	FAssertMsg(iCultureCitiesNeeded > 0, "CultureVictory Strategy should not be true");

	CvCity* pLoopCity;
	CvPlot* pBestPlot;
	CvCity* pBestCity;
	SpecialistTypes eBestSpecialist;
	int iLoop, iValue, iBestValue;

	pBestPlot = NULL;
	eBestSpecialist = NO_SPECIALIST;

	pBestCity = NULL;
	
	iBestValue = 0;
	iLoop = 0;
	
	int iTargetCultureRank = iCultureCitiesNeeded;
	while (iTargetCultureRank > 0 && pBestCity == NULL)
	{
		for (pLoopCity = GET_PLAYER(getOwnerINLINE()).firstCity(&iLoop); pLoopCity != NULL; pLoopCity = GET_PLAYER(getOwnerINLINE()).nextCity(&iLoop))
		{
			if (AI_plotValid(pLoopCity->plot()))
			{
				// instead of commerce rate rank should use the culture on tile...
				if (pLoopCity->findCommerceRateRank(COMMERCE_CULTURE) == iTargetCultureRank)
				{
					// if the city is a fledgling, probably building culture, try next higher city
					if (pLoopCity->getCultureLevel() < 2)
					{
						break;
					}
					
					// if we cannot path there, try the next higher culture city
					if (!generatePath(pLoopCity->plot(), 0, true))
					{
						break;
					}

					pBestCity = pLoopCity;
					pBestPlot = pLoopCity->plot();
					if (bGreatWork)
					{
						if (canGreatWork(pBestPlot))
						{
							break;
						}
					}

					for (int iI = 0; iI < GC.getNumSpecialistInfos(); iI++)
					{
						if (canJoin(pBestPlot, ((SpecialistTypes)iI)))
						{
							iValue = pLoopCity->AI_specialistValue(((SpecialistTypes)iI), pLoopCity->AI_avoidGrowth(), false);

							if (iValue > iBestValue)
							{
								iBestValue = iValue;
								eBestSpecialist = ((SpecialistTypes)iI);
							}
						}
					}

					if (eBestSpecialist == NO_SPECIALIST)
					{
						bJoin = false;
						if (canGreatWork(pBestPlot))
						{
							bGreatWork = true; 
							break;                        
						}
						bGreatWork = false;
					}
					break;
				}
			}
		}
	
		iTargetCultureRank--;
	}


	FAssertMsg(bGreatWork || bJoin, "This wasn't a Great Artist");
	
	if (pBestCity == NULL)
	{
	    //should try to airlift there...
	    return false;
	}


    if (atPlot(pBestPlot))
    {
        if (bGreatWork)
        {
			PAEAILogGreatReason(this, "Strategie Kultursieg");
            getGroup()->pushMission(MISSION_GREAT_WORK);
            return true;
        }
        if (bJoin)
        {
			PAEAILogGreatReason(this, "Strategie Kultursieg, Wert %d", iBestValue);
            getGroup()->pushMission(MISSION_JOIN, eBestSpecialist);
            return true;
        }
        FAssert(false);
        return false;		    
    }
    else
    {
        FAssert(!atPlot(pBestPlot));
        getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
        return true;
    }
}    

bool CvUnitAI::AI_poach()
{
	CvPlot* pLoopPlot;
	int iX, iY;
	
	int iBestPoachValue = 0;
	CvPlot* pBestPoachPlot = NULL;
	TeamTypes eBestPoachTeam = NO_TEAM;
	
	if (!GC.getGameINLINE().isOption(GAMEOPTION_AGGRESSIVE_AI))
	{
		return false;
	}
	
	if (GET_TEAM(getTeam()).getNumMembers() > 1)
	{
		return false;
	}
	
	int iNoPoachRoll = GET_PLAYER(getOwnerINLINE()).AI_totalUnitAIs(UNITAI_WORKER);
	iNoPoachRoll += GET_PLAYER(getOwnerINLINE()).getNumCities();
	iNoPoachRoll = std::max(0, (iNoPoachRoll - 1) / 2);
	if (GC.getGameINLINE().getSorenRandNum(iNoPoachRoll, "AI Poach") > 0)
	{
		return false;
	}

	if (GET_TEAM(getTeam()).getAnyWarPlanCount(true) > 0)
	{
		return false;
	}
	
	FAssert(canAttack());
	
	
	
	int iRange = 1;
	//Look for a unit which is non-combat
	//and has a capture unit type
	for (iX = -iRange; iX <= iRange; iX++)
	{
		for (iY = -iRange; iY <= iRange; iY++)
		{
			if (iX != 0 && iY != 0)
			{
				pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iX, iY);
				if ((pLoopPlot != NULL) && (pLoopPlot->getTeam() != getTeam()) && pLoopPlot->isVisible(getTeam(), false))
				{
					int iPoachCount = 0;
					int iDefenderCount = 0;
					CvUnit* pPoachUnit = NULL;
					CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
					while (pUnitNode != NULL)
					{
						CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
						pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
						if ((pLoopUnit->getTeam() != getTeam())
							&& GET_TEAM(getTeam()).canDeclareWar(pLoopUnit->getTeam()))
						{
							if (!pLoopUnit->canDefend())
							{
								if (pLoopUnit->getCaptureUnitType(getCivilizationType()) != NO_UNIT)
								{
									iPoachCount++;
									pPoachUnit = pLoopUnit;						
								}
							}
							else
							{
								iDefenderCount++;
							}
						}
					}
					
					if (pPoachUnit != NULL)
					{
						if (iDefenderCount == 0 && getGroup()->maxMoves() >= 2 * GC.getMOVE_DENOMINATOR() && getGroup()->movesLeft() > pLoopPlot->movementCost(this, plot())) // 7.24 kein Koeder
						{
							int iValue = iPoachCount * 100;
							iValue -= iNoPoachRoll * 25;
							if (iValue > iBestPoachValue)
							{
								iBestPoachValue = iValue;
								pBestPoachPlot = pLoopPlot;
								eBestPoachTeam = pPoachUnit->getTeam();
							}
						}
					}
				}
			}
		}
	}
	
	if (pBestPoachPlot != NULL)
	{
		//No war roll.
		if (!GET_TEAM(getTeam()).AI_performNoWarRolls(eBestPoachTeam))
		{
			GET_TEAM(getTeam()).declareWar(eBestPoachTeam, true, WARPLAN_LIMITED);
			
			FAssert(!atPlot(pBestPoachPlot));
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPoachPlot->getX_INLINE(), pBestPoachPlot->getY_INLINE(), MOVE_DIRECT_ATTACK);
			return true;
		}
		
	}
	
	return false;
}

// PAE 7.23 Belagerung ueber einen Fluss: auf ein Nachbarfeld der Stadt ohne Flussuebergang wechseln,
// das diese Runde erreichbar ist und auf dem kein Feind steht; bestes Feld nach Verteidigungsbonus
bool CvUnitAI::AI_siegeAvoidRiver(CvCity* pCity)
{
	if (pCity == NULL || !plot()->isRiverCrossing(directionXY(plot(), pCity->plot())))
	{
		return false;
	}
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	for (int iDir = 0; iDir < NUM_DIRECTION_TYPES; iDir++)
	{
		CvPlot* pAdj = plotDirection(pCity->getX_INLINE(), pCity->getY_INLINE(), (DirectionTypes)iDir);
		if (pAdj == NULL || atPlot(pAdj) || pAdj->isWater() || pAdj->isPeak() || !AI_plotValid(pAdj) || pAdj->isVisibleEnemyUnit(this))
		{
			continue;
		}
		if (pAdj->isRiverCrossing(directionXY(pAdj, pCity->plot())))
		{
			continue;
		}
		int iPathTurns;
		if (!generatePath(pAdj, 0, true, &iPathTurns) || iPathTurns > 1)
		{
			continue;
		}
		int iValue = 100 + std::max(0, pAdj->defenseModifier(getTeam(), false));
		if (iValue > iBestValue)
		{
			iBestValue = iValue;
			pBestPlot = pAdj;
		}
	}
	if (pBestPlot == NULL)
	{
		return false;
	}
	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s BELAGERUNG %s: Stapel %d Einheiten wechselt die Seite, kein Fluss bei %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(), getGroup()->getNumUnits(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	}
	getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	return true;
}

// PAE 7.23 Umland einer belagerten Stadt pluendern: eine Einheit des Stapels (nicht der Kopf, Stapel bleibt mindestens 3)
// zerstoert eine Verbesserung im Stadtradius, zuerst Nahrungsressourcen (Hunger in der Stadt), dann Bergminen (Produktion).
// Nur Felder, die diese Runde erreichbar sind und auf denen kein Feind steht
bool CvUnitAI::AI_siegePillage(CvSelectionGroup* pGroup, CvPlot* pCityPlot)
{
	CvCity* pCity = pCityPlot->getPlotCity();
	if (GC.getDefineINT("PAE_AI_SIEGE_PILLAGE") <= 0 || pGroup == NULL || pCity == NULL || pGroup->getNumUnits() < 4)
	{
		return false;
	}
	PlayerTypes eCityOwner = pCity->getOwnerINLINE();
	CvUnit* pGroupHead = pGroup->getHeadUnit();

	// 7.23 nur Nachbarfelder oder das eigene Feld, ohne Wegsuche (Absturzverdacht mit K-Mod-Wegsuche fuer
	// eine Einheit mitten in einer Gruppe); Ablaufspuren im Log, um einen Absturz einzugrenzen
	if (PAE_AI_LOG_ON(2))
	{
		PAEAILog("%s PLUENDERN %s: Suche, Stapel %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(), pGroup->getNumUnits());
	}

	CvUnit* pBestUnit = NULL;
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit == NULL || pUnit == pGroupHead || pUnit == this || !pUnit->canMove() || !pUnit->canAttack() || pUnit->getMoves() + GC.getMOVE_DENOMINATOR() > pUnit->maxMoves())
		{
			continue; // nur mit noch ganzem Bewegungspunkt
		}
		for (int iI = 0; iI < NUM_CITY_PLOTS; iI++)
		{
			CvPlot* pLoopPlot = pCity->getCityIndexPlot(iI);
			if (pLoopPlot == NULL || pLoopPlot == pCityPlot || pLoopPlot->isCity() || pLoopPlot->getImprovementType() == NO_IMPROVEMENT)
			{
				continue;
			}
			if (pLoopPlot->getOwnerINLINE() != eCityOwner || plotDistance(pUnit->getX_INLINE(), pUnit->getY_INLINE(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE()) > 1)
			{
				continue;
			}
			if (!pUnit->canPillage(pLoopPlot) || pLoopPlot->isVisibleEnemyUnit(pUnit) || (!pUnit->atPlot(pLoopPlot) && !pUnit->canMoveInto(pLoopPlot)))
			{
				continue;
			}
			// 7.23 nach dem Zug muss noch Bewegung zum Pluendern bleiben, sonst verfiel der Auftrag (Theben vor Argos: dieselbe Farm 3 mal)
			if (!pUnit->atPlot(pLoopPlot) && pLoopPlot->movementCost(pUnit, pUnit->plot()) >= pUnit->movesLeft())
			{
				continue;
			}
			ImprovementTypes eImp = pLoopPlot->getImprovementType();
			int iValue = 10;
			iValue += 20 * std::max(0, pLoopPlot->calculateImprovementYieldChange(eImp, YIELD_FOOD, eCityOwner));
			iValue += 15 * std::max(0, pLoopPlot->calculateImprovementYieldChange(eImp, YIELD_PRODUCTION, eCityOwner));
			iValue += 5 * std::max(0, pLoopPlot->calculateImprovementYieldChange(eImp, YIELD_COMMERCE, eCityOwner));
			BonusTypes eBonus = pLoopPlot->getBonusType(getTeam());
			if (eBonus != NO_BONUS && GC.getBonusInfo(eBonus).getYieldChange(YIELD_FOOD) > 0)
			{
				iValue += 100; // Nahrungsressource: Hunger in der belagerten Stadt
			}
			if ((pLoopPlot->isHills() || pLoopPlot->isPeak()) && pLoopPlot->calculateImprovementYieldChange(eImp, YIELD_PRODUCTION, eCityOwner) > 0)
			{
				iValue += 60; // Bergmine: Produktion
			}
			if (pLoopPlot->isBeingWorked())
			{
				iValue *= 2;
			}
			if (!pUnit->atPlot(pLoopPlot))
			{
				iValue = iValue * 3 / 4;
			}
			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				pBestUnit = pUnit;
				pBestPlot = pLoopPlot;
			}
		}
	}
	if (pBestUnit == NULL)
	{
		return false;
	}

	if (PAE_AI_LOG_ON(1))
	{
		BonusTypes eBonus = pBestPlot->getBonusType(getTeam());
		CvString szBonus;
		if (eBonus != NO_BONUS)
		{
			szBonus.Format(" (%s)", GC.getBonusInfo(eBonus).getType());
		}
		PAEAILog("%s BELAGERUNG %s: %s pluendert %s bei %d,%d%s, Wert %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(),
			GC.getUnitInfo(pBestUnit->getUnitType()).getType(), GC.getImprovementInfo(pBestPlot->getImprovementType()).getType(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(),
			szBonus.c_str(), iBestValue);
	}
	ImprovementTypes eOldImp = pBestPlot->getImprovementType();
	pBestUnit->joinGroup(NULL);
	CvSelectionGroup* pPillageGroup = pBestUnit->getGroup();
	if (pPillageGroup == NULL)
	{
		return false;
	}
	if (PAE_AI_LOG_ON(2))
	{
		PAEAILog("%s PLUENDERN: abgetrennt, Auftrag folgt", PAEAILogPlayer(getOwnerINLINE()).c_str());
	}
	if (!pBestUnit->atPlot(pBestPlot))
	{
		pPillageGroup->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
		pPillageGroup->pushMission(MISSION_PILLAGE, -1, -1, 0, true);
	}
	else
	{
		pPillageGroup->pushMission(MISSION_PILLAGE);
	}
	// 7.23 Ergebnis pruefen, Verbesserung muss weg oder verfallen sein
	if (PAE_AI_LOG_ON(1) && pBestPlot->getImprovementType() == eOldImp)
	{
		PAEAILog("%s PLUENDERN %s: bei %d,%d nicht ausgefuehrt", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	}
	if (PAE_AI_LOG_ON(2))
	{
		PAEAILog("%s PLUENDERN: Auftrag erteilt", PAEAILogPlayer(getOwnerINLINE()).c_str());
	}
	return true;
}

// PAE 7.23 Heiler (UNITCOMBAT_HEALER) geht mit einem Angriffsstapel: Stapel aus mindestens 3 Einheiten
// mit Stadtangreifer an der Spitze und ohne Heiler. Auf demselben Feld beitreten, sonst bis 3 Felder hinziehen
static bool PAEGroupHasHealer(CvSelectionGroup* pGroup)
{
	static UnitCombatTypes eHealer = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_HEALER");
	for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
	{
		CvUnit* pUnit = ::getUnit(pNode->m_data);
		if (pUnit != NULL && pUnit->getUnitCombatType() == eHealer)
		{
			return true;
		}
	}
	return false;
}

bool CvUnitAI::AI_healerJoinStack()
{
	static UnitCombatTypes eHealer = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_HEALER");
	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || getUnitCombatType() != eHealer || getGroup()->getNumUnits() != 1 || getTransportUnit() != NULL)
	{
		return false;
	}

	CvSelectionGroup* pBestGroup = NULL;
	CvPlot* pBestPlot = NULL;
	int iBestDist = MAX_INT;
	for (int iDX = -3; iDX <= 3; iDX++)
	{
		for (int iDY = -3; iDY <= 3; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot->area() != area())
			{
				continue;
			}
			for (CLLNode<IDInfo>* pNode = pLoopPlot->headUnitNode(); pNode != NULL; pNode = pLoopPlot->nextUnitNode(pNode))
			{
				CvUnit* pUnit = ::getUnit(pNode->m_data);
				if (pUnit == NULL || pUnit->getOwnerINLINE() != getOwnerINLINE() || pUnit->getGroup() == getGroup())
				{
					continue;
				}
				CvSelectionGroup* pGroup = pUnit->getGroup();
				CvUnit* pHead = pGroup->getHeadUnit();
				if (pHead == NULL || pGroup->getNumUnits() < 3 || pHead->AI_getUnitAIType() != UNITAI_ATTACK_CITY || PAEGroupHasHealer(pGroup))
				{
					continue;
				}
				int iDist = std::max(abs(iDX), abs(iDY));
				if (iDist < iBestDist)
				{
					iBestDist = iDist;
					pBestGroup = pGroup;
					pBestPlot = pLoopPlot;
				}
			}
		}
	}
	if (pBestGroup == NULL)
	{
		return false;
	}

	if (atPlot(pBestPlot))
	{
		if (PAE_AI_LOG_ON(2))
		{
			PAEAILog("%s HEILER %s bei %d,%d geht mit Stapel aus %d Einheiten", PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getX_INLINE(), getY_INLINE(), pBestGroup->getNumUnits());
		}
		joinGroup(pBestGroup);
		return true;
	}

	// nur in eigenem Gebiet und wenn diese Runde erreichbar, sonst kein Alleingang
	int iPathTurns;
	if (pBestPlot->getOwnerINLINE() == getOwnerINLINE() && generatePath(pBestPlot, MOVE_SAFE_TERRITORY, true, &iPathTurns) && iPathTurns <= 1)
	{
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), MOVE_SAFE_TERRITORY);
		return true;
	}
	return false;
}

// 7.23 Stadt kam vor hoechstens 10 Runden von einem anderen Besitzer
static bool PAEIsNewCity(const CvCity* pCity)
{
	return (pCity->getPreviousOwner() != NO_PLAYER && pCity->getPreviousOwner() != pCity->getOwnerINLINE()
		&& GC.getGameINLINE().getGameTurn() - pCity->getGameTurnAcquired() <= 10);
}

// 7.23 so viele Verteidiger soll eine frisch uebernommene Stadt mindestens haben
static int PAENewCityDefenders(const CvCity* pCity)
{
	return (GET_PLAYER(pCity->getOwnerINLINE()).AI_getPlotDanger(pCity->plot(), 3) > 0) ? 3 : 2;
}

static bool PAECanGuardCity(const CvUnit* pUnit)
{
	static UnitCombatTypes eSiege = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SIEGE");
	if (pUnit->getDomainType() != DOMAIN_LAND || !pUnit->canDefend() || !pUnit->isMilitaryHappiness() || pUnit->getUnitCombatType() == eSiege)
	{
		return false;
	}
	switch (pUnit->AI_getUnitAIType())
	{
	case UNITAI_ATTACK:
	case UNITAI_ATTACK_CITY:
	case UNITAI_COLLATERAL:
	case UNITAI_PILLAGE:
	case UNITAI_RESERVE:
	case UNITAI_COUNTER:
	case UNITAI_CITY_COUNTER:
	case UNITAI_CITY_DEFENSE:
		return true;
	default:
		return false;
	}
}

// 7.24 Wachen einer Stadt ohne Einheiten in Siedler-Gruppen
int PAECountCityGuards(const CvPlot* pPlot, PlayerTypes ePlayer, const CvUnit* pSkip)
{
	int iCount = 0;
	CLLNode<IDInfo>* pUnitNode = pPlot->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pPlot->nextUnitNode(pUnitNode);
		if (pLoopUnit != NULL && pLoopUnit != pSkip && pLoopUnit->getOwnerINLINE() == ePlayer && PAECanGuardCity(pLoopUnit)
			&& pLoopUnit->getGroup()->countNumUnitAIType(UNITAI_SETTLE) == 0)
		{
			iCount++;
		}
	}
	return iCount;
}

// 7.24 neu gebaute Einheit geht gleich als Begleitschutz zu einem wartenden Siedler, wenn die Stadt eine andere Wache behaelt
bool PAEEscortNewUnit(CvUnit* pUnit, CvString& szInfo)
{
	CvPlot* pPlot = pUnit->plot();
	if (pUnit->isHuman() || pUnit->isBarbarian() || pPlot == NULL || !pPlot->isCity() || !PAECanGuardCity(pUnit))
	{
		return false;
	}
	CvUnit* pSettler = NULL;
	CLLNode<IDInfo>* pUnitNode = pPlot->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pPlot->nextUnitNode(pUnitNode);
		if (pLoopUnit != NULL && pLoopUnit->getOwnerINLINE() == pUnit->getOwnerINLINE() && PAESettlerNeedsEscort(pLoopUnit))
		{
			pSettler = pLoopUnit;
			break;
		}
	}
	if (pSettler == NULL)
	{
		return false;
	}
	int iGuards = PAECountCityGuards(pPlot, pUnit->getOwnerINLINE(), pUnit);
	if (iGuards < 1)
	{
		szInfo = "bleibt als Wache, Siedler wartet, Stadt hat sonst keine Wache";
		return false;
	}
	CvSelectionGroup* pSettlerGroup = pSettler->getGroup();
	if (pSettlerGroup->getActivityType() != ACTIVITY_AWAKE)
	{
		pSettlerGroup->setActivityType(ACTIVITY_AWAKE);
	}
	if (pUnit->AI_getUnitAIType() != UNITAI_CITY_DEFENSE)
	{
		pUnit->AI_setUnitAIType(UNITAI_CITY_DEFENSE);
	}
	pUnit->joinGroup(pSettlerGroup);
	szInfo.Format("geht als Begleitschutz zum wartenden Siedler, Stadt behaelt %d Wachen", iGuards);
	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s SIEDLER in %s bekommt Begleitschutz: neu gebaute %s, Grund: Siedler wartet auf Begleitschutz, Stadt behaelt %d Wachen", PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(),
			PAEAILogName(pPlot->getPlotCity()->getName().GetCString()).c_str(), pUnit->getUnitInfo().getType(), iGuards);
	}
	return true;
}

static const char* PAEMissionAIName(MissionAITypes eMissionAI)
{
	switch (eMissionAI)
	{
	case MISSIONAI_SHADOW: return "folgt Gruppe";
	case MISSIONAI_GROUP: return "schliesst sich Gruppe an";
	case MISSIONAI_LOAD_ASSAULT: return "Schiff fuer Angriff";
	case MISSIONAI_LOAD_SETTLER: return "Schiff fuer Siedler";
	case MISSIONAI_LOAD_SPECIAL: return "Schiff, Sonderauftrag";
	case MISSIONAI_GUARD_CITY: return "bewacht Stadt";
	case MISSIONAI_GUARD_BONUS: return "bewacht Ressource";
	case MISSIONAI_GUARD_TRADE_NET: return "bewacht Handelsnetz";
	case MISSIONAI_EXPLORE: return "erkundet";
	case MISSIONAI_PILLAGE: return "pluendert";
	case MISSIONAI_FOUND: return "Siedlerzug";
	case MISSIONAI_BUILD: return "baut";
	case MISSIONAI_ASSAULT: return "Angriff";
	case MISSIONAI_PICKUP: return "wird abgeholt";
	case NO_MISSIONAI: return "kein Auftrag";
	default: return "anderer Auftrag";
	}
}

// 7.24 Stadtwache einer KI zieht aus einer eigenen Stadt ab: wohin, Auftrag, verbleibende Wachen, einmal je Einheit und Runde
void PAELogGuardLeaves(const CvUnit* pUnit, const CvPlot* pOldPlot, const CvPlot* pNewPlot)
{
	if (!PAE_AI_LOG_ON(2) || pUnit == NULL || pOldPlot == NULL || pNewPlot == NULL || pOldPlot == pNewPlot || pUnit->isHuman() || pUnit->isBarbarian()
		|| pUnit->getDomainType() != DOMAIN_LAND || pUnit->AI_getUnitAIType() != UNITAI_CITY_DEFENSE)
	{
		return;
	}
	CvCity* pCity = pOldPlot->getPlotCity();
	if (pCity == NULL || pCity->getOwnerINLINE() != pUnit->getOwnerINLINE() || pNewPlot->getPlotCity() == pCity)
	{
		return;
	}
	static std::map<int, int> s_mapLogged; // Einheit -> Runde
	int iKey = pUnit->getOwnerINLINE() * 1000000 + pUnit->getID();
	int iTurn = GC.getGameINLINE().getGameTurn();
	std::map<int, int>::iterator it = s_mapLogged.find(iKey);
	if (it != s_mapLogged.end() && it->second == iTurn)
	{
		return;
	}
	s_mapLogged[iKey] = iTurn;

	CvSelectionGroup* pGroup = pUnit->getGroup();
	MissionAITypes eMissionAI = (pGroup != NULL) ? pGroup->AI_getMissionAIType() : NO_MISSIONAI;
	CvPlot* pMissionPlot = (pGroup != NULL) ? pGroup->AI_getMissionAIPlot() : NULL;
	CvUnit* pHead = (pGroup != NULL) ? pGroup->getHeadUnit() : NULL;
	CvString szTarget;
	if (pMissionPlot != NULL)
	{
		szTarget.Format(" bei %d,%d%s%s", pMissionPlot->getX_INLINE(), pMissionPlot->getY_INLINE(), pMissionPlot->isCity() ? " " : "",
			pMissionPlot->isCity() ? PAEAILogName(pMissionPlot->getPlotCity()->getName().GetCString()).c_str() : "");
	}
	PAEAILog("%s STADTWACHE %s verlaesst %s nach %d,%d, Grund: %s%s | Gruppe %d Einheiten, Kopf %s als %s, gebaut vor %d Runden, bleiben %d Wachen, Mindestverteidigung %d",
		PAEAILogPlayer(pUnit->getOwnerINLINE()).c_str(), pUnit->getUnitInfo().getType(), PAEAILogName(pCity->getName().GetCString()).c_str(),
		pNewPlot->getX_INLINE(), pNewPlot->getY_INLINE(), PAEMissionAIName(eMissionAI), szTarget.c_str(),
		(pGroup != NULL) ? pGroup->getNumUnits() : 1, (pHead != NULL) ? pHead->getUnitInfo().getType() : "-",
		(pHead != NULL && pHead->AI_getUnitAIType() != NO_UNITAI) ? GC.getUnitAIInfo(pHead->AI_getUnitAIType()).getType() : "NO_UNITAI",
		iTurn - pUnit->getGameTurnCreated(), PAECountCityGuards(pOldPlot, pUnit->getOwnerINLINE(), pUnit), static_cast<CvCityAI*>(pCity)->AI_minDefenders());
}

// 7.23 Begleitschutz fuer einen Siedler, der ohne Verteidiger in einer eigenen Stadt steht und im Gebiet siedeln kann
// Ueberzaehlige Verteidiger der Stadt, sonst ein gesunder Kaempfer aus einem Stapel hoechstens 2 Felder entfernt
bool CvUnitAI::AI_escortSettler()
{
	PROFILE_FUNC();

	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || !canMove() || getTransportUnit() != NULL || plot()->isWater()
		|| area()->getNumAIUnits(getOwnerINLINE(), UNITAI_SETTLE) == 0)
	{
		return false;
	}

	CvSelectionGroup* pGroup = getGroup();
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	const int iNumUnits = pGroup->getNumUnits();

	// nur wenn es im Gebiet etwas zu besiedeln gibt
	int iBestSiteValue = 0;
	CvPlot* pRazeSite = kOwner.AI_getRazeSitePlot();
	// 7.23 ohne Stadtplatz nur fuer Siedler, die ohne Schiff ueber Land gehen
	bool bOnlyLandSite = (pRazeSite == NULL || pRazeSite->getArea() != getArea()) && kOwner.AI_getNumAreaCitySites(getArea(), iBestSiteValue) == 0;

	// Siedler suchen
	CvUnit* pSettler = NULL;
	int iBestDist = 3;
	int iLoop;
	for (CvUnit* pLoopUnit = kOwner.firstUnit(&iLoop); pLoopUnit != NULL; pLoopUnit = kOwner.nextUnit(&iLoop))
	{
		if (pLoopUnit->AI_getUnitAIType() != UNITAI_SETTLE || pLoopUnit->area() != area() || pLoopUnit->getTransportUnit() != NULL)
		{
			continue;
		}
		int iDist = plotDistance(getX_INLINE(), getY_INLINE(), pLoopUnit->getX_INLINE(), pLoopUnit->getY_INLINE());
		if (iDist >= iBestDist || !pLoopUnit->plot()->isCity() || pLoopUnit->plot()->getOwnerINLINE() != getOwnerINLINE() || pLoopUnit->getGroup()->canDefend())
		{
			continue;
		}
		if (kOwner.AI_unitTargetMissionAIs(pLoopUnit, MISSIONAI_GROUP, pGroup) == 0)
		{
			pSettler = pLoopUnit;
			iBestDist = iDist;
		}
	}
	if (pSettler == NULL)
	{
		return false;
	}
	if (bOnlyLandSite && (!PAESettlerSkipsShip(pSettler) || PAESettlerLandSite(pSettler, false, NULL, NULL) == NULL))
	{
		return false;
	}

	// eine Stadt behaelt mindestens 2 Verteidiger, kleine Staedte einen
	CvCity* pHere = plot()->getPlotCity();
	if (pHere != NULL && pHere->getOwnerINLINE() == getOwnerINLINE())
	{
		if (plot()->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE()) - 1 < std::min(2, static_cast<CvCityAI*>(pHere)->AI_minDefenders()))
		{
			return false;
		}
	}
	else if ((iNumUnits > 1 && iNumUnits < 4) || kOwner.AI_getAnyPlotDanger(plot(), 1))
	{
		// kleine Trupps und Stapel am Feind bleiben beisammen
		return false;
	}

	// Einheit waehlen: einzelne selbst, aus einem Stapel nie der Anfuehrer, moeglichst kein Stadtangreifer
	CvUnit* pSend = NULL;
	int iBestUnit = 0;
	CLLNode<IDInfo>* pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);
		if (pLoopUnit == NULL)
		{
			continue;
		}
		if (pLoopUnit->AI_getUnitAIType() == UNITAI_SETTLE || pLoopUnit->AI_getUnitAIType() == UNITAI_WORKER)
		{
			return false;
		}
		if ((iNumUnits > 1 && pLoopUnit == this) || !pLoopUnit->canMove() || !PAECanGuardCity(pLoopUnit) || pLoopUnit->getDamage() * 100 > pLoopUnit->maxHitPoints() * 30)
		{
			continue;
		}
		int iUnitValue = 100 - 10 * std::min(9, pLoopUnit->getLevel());
		if (!pLoopUnit->noDefensiveBonus())
		{
			iUnitValue += 200;
		}
		if (pLoopUnit->AI_getUnitAIType() != UNITAI_ATTACK_CITY)
		{
			iUnitValue += 100;
		}
		if (iUnitValue > iBestUnit)
		{
			iBestUnit = iUnitValue;
			pSend = pLoopUnit;
		}
	}
	if (pSend == NULL)
	{
		return false;
	}

	int iPathTurns = 0;
	if (iBestDist > 0 && (!pSend->generatePath(pSettler->plot(), MOVE_SAFE_TERRITORY, true, &iPathTurns) || iPathTurns > 2))
	{
		return false;
	}

	// 7.23 wiederholter Begleitschutz fuer denselben Siedler: Lage der Siedler-Gruppe ins Log
	// Daker T154 bis T200: 44 Mal Begleitschutz in Portus Namnetus, Siedler zog nie los, keine Warte-Zeile
	static std::map<int, std::pair<int, int> > s_mapPAEEscortCount; // Siedler-ID -> erste Runde, Anzahl
	int iEscortKey = pSettler->getOwnerINLINE() * 1000000 + pSettler->getID();
	std::map<int, std::pair<int, int> >::iterator itEscort = s_mapPAEEscortCount.find(iEscortKey);
	if (itEscort == s_mapPAEEscortCount.end() || GC.getGameINLINE().getGameTurn() - itEscort->second.first > 20)
	{
		s_mapPAEEscortCount[iEscortKey] = std::make_pair(GC.getGameINLINE().getGameTurn(), 1);
	}
	else
	{
		itEscort->second.second++;
	}
	int iEscortTimes = s_mapPAEEscortCount[iEscortKey].second;
	CvSelectionGroup* pSettlerGroup = pSettler->getGroup();

	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s SIEDLER in %s bekommt Begleitschutz: %s von %d,%d, %d Runden, aus Gruppe mit %d Einheiten%s", PAEAILogPlayer(getOwnerINLINE()).c_str(),
			PAEAILogName(pSettler->plot()->getPlotCity()->getName().GetCString()).c_str(), GC.getUnitInfo(pSend->getUnitType()).getType(), pSend->getX_INLINE(), pSend->getY_INLINE(), iPathTurns, iNumUnits,
			(iEscortTimes >= 3) ? CvString::format(", zum %d. Mal seit %d Runden, Siedler-Gruppe %d Einheiten, Kopf %s, Aktivitaet %d, Auftrag %d, Bewegung %d, Siedler seit %d Runden",
				iEscortTimes, GC.getGameINLINE().getGameTurn() - s_mapPAEEscortCount[iEscortKey].first, pSettlerGroup->getNumUnits(),
				(pSettlerGroup->getHeadUnit() != NULL) ? GC.getUnitInfo(pSettlerGroup->getHeadUnit()->getUnitType()).getType() : "-",
				(int)pSettlerGroup->getActivityType(), (pSettlerGroup->headMissionQueueNode() != NULL) ? (int)pSettlerGroup->headMissionQueueNode()->m_data.eMissionType : -1,
				pSettler->getMoves(), GC.getGameINLINE().getGameTurn() - pSettler->getGameTurnCreated()).c_str() : "");
	}
	// 7.23 schlafende oder befestigte Siedler-Gruppe wecken, sonst kommt ihr Kopf nie an die Reihe
	if (pSettlerGroup->getActivityType() != ACTIVITY_AWAKE)
	{
		pSettlerGroup->setActivityType(ACTIVITY_AWAKE);
	}

	if (iNumUnits > 1)
	{
		pSend->joinGroup(NULL);
	}
	// danach Wache der neuen Stadt
	if (pSend->AI_getUnitAIType() != UNITAI_CITY_DEFENSE)
	{
		pSend->AI_setUnitAIType(UNITAI_CITY_DEFENSE);
	}
	if (iBestDist == 0)
	{
		pSend->joinGroup(pSettler->getGroup());
	}
	else
	{
		pSend->getGroup()->pushMission(MISSION_MOVE_TO_UNIT, pSettler->getOwnerINLINE(), pSettler->getID(), MOVE_SAFE_TERRITORY, false, false, MISSIONAI_GROUP, NULL, pSettler);
	}
	return (pSend == this);
}

// 7.23 Nach Kulturwechsel, Ueberlaufen, Kapitulation oder Eroberung:
// der letzte Verteidiger bleibt in der Stadt, fehlende kommen aus der Naehe
// Keramos fiel eine Runde nach dem Kulturwechsel ohne Verteidiger an die Barbaren zurueck
// true, wenn diese Gruppe einen Auftrag bekam
bool CvUnitAI::AI_guardNewCity()
{
	PROFILE_FUNC();

	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || !canMove() || getTransportUnit() != NULL || plot()->isWater())
	{
		return false;
	}

	CvSelectionGroup* pGroup = getGroup();
	int iNumUnits = pGroup->getNumUnits();
	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvCity* pHere = plot()->getPlotCity();
	if (pHere != NULL && pHere->getOwnerINLINE() != getOwnerINLINE())
	{
		pHere = NULL;
	}
	int iHere = 0;

	if (pHere != NULL)
	{
		iHere = plot()->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE());
		// 1. letzter Verteidiger bleibt
		if (iNumUnits == 1 && iHere <= 1 && PAEIsNewCity(pHere) && PAECanGuardCity(this))
		{
			if (PAE_AI_LOG_ON(2))
			{
				PAEAILog("%s NEUE STADT %s: %s bleibt, Grund: letzter Verteidiger", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pHere->getName().GetCString()).c_str(), GC.getUnitInfo(getUnitType()).getType());
			}
			pGroup->pushMission((canFortify(plot()) ? MISSION_FORTIFY : MISSION_SKIP), -1, -1, 0, false, false, MISSIONAI_GUARD_CITY, NULL);
			return true;
		}
	}

	// 2. Einheit waehlen: einzelne selbst, aus einem Stapel nie der Anfuehrer, moeglichst kein Stadtangreifer und keine Berittenen
	CvUnit* pSend = NULL;
	int iBestUnit = 0;
	CLLNode<IDInfo>* pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);
		// Geleit von Siedlern und Arbeitern bleibt beisammen
		if (pLoopUnit != NULL && (pLoopUnit->AI_getUnitAIType() == UNITAI_SETTLE || pLoopUnit->AI_getUnitAIType() == UNITAI_WORKER))
		{
			return false;
		}
		if (pLoopUnit == NULL || (iNumUnits > 1 && pLoopUnit == this) || !pLoopUnit->canMove() || !PAECanGuardCity(pLoopUnit) || pLoopUnit->getDamage() * 2 > pLoopUnit->maxHitPoints())
		{
			continue;
		}
		int iUnitValue = 100 - (pLoopUnit->getDamage() * 50) / std::max(1, pLoopUnit->maxHitPoints());
		if (!pLoopUnit->noDefensiveBonus())
		{
			iUnitValue += 200;
		}
		if (pLoopUnit->AI_getUnitAIType() != UNITAI_ATTACK_CITY)
		{
			iUnitValue += 100;
		}
		if (iUnitValue > iBestUnit)
		{
			iBestUnit = iUnitValue;
			pSend = pLoopUnit;
		}
	}
	if (pSend == NULL)
	{
		return false;
	}
	// Angreifer, kleine Stapel im Feld und Berittene nur fuer leere Staedte
	bool bOnlyEmpty = (pSend->noDefensiveBonus() || pSend->AI_getUnitAIType() == UNITAI_ATTACK_CITY || (pHere == NULL && iNumUnits > 1));

	// so viele muessen in der eigenen Stadt bleiben
	int iKeep = 0;
	int iKeepEmpty = 0;
	if (pHere != NULL)
	{
		bool bDanger = (kOwner.AI_getPlotDanger(plot(), 2) > 0);
		iKeep = std::max(1, pHere->AI_minDefenders());
		iKeepEmpty = bDanger ? iKeep : 1;
		if (PAEIsNewCity(pHere))
		{
			iKeep = std::max(iKeep, PAENewCityDefenders(pHere));
			iKeepEmpty = std::max(iKeepEmpty, bDanger ? 2 : 1);
		}
		if (iHere - 1 < iKeepEmpty)
		{
			return false;
		}
	}

	// 3. Stadt suchen
	CvCity* pBestCity = NULL;
	int iBestValue = 0;
	int iBestHave = 0;
	int iBestNeed = 0;
	int iBestPath = 0;
	int iLoop;
	for (CvCity* pLoopCity = kOwner.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kOwner.nextCity(&iLoop))
	{
		CvPlot* pCityPlot = pLoopCity->plot();
		if (!PAEIsNewCity(pLoopCity) || pLoopCity == pHere || pLoopCity->area() != area())
		{
			continue;
		}
		if (plotDistance(getX_INLINE(), getY_INLINE(), pLoopCity->getX_INLINE(), pLoopCity->getY_INLINE()) > 8 || pCityPlot->isVisibleEnemyUnit(this))
		{
			continue;
		}
		int iHave = pCityPlot->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE());
		int iNeed = PAENewCityDefenders(pLoopCity);
		if (iHave >= iNeed)
		{
			continue;
		}
		// schon unterwegs
		int iGroupLoop;
		for (CvSelectionGroup* pLoopGroup = kOwner.firstSelectionGroup(&iGroupLoop); pLoopGroup != NULL; pLoopGroup = kOwner.nextSelectionGroup(&iGroupLoop))
		{
			if (pLoopGroup != pGroup && pLoopGroup->AI_getMissionAIType() == MISSIONAI_GUARD_CITY && pLoopGroup->AI_getMissionAIPlot() == pCityPlot && pLoopGroup->plot() != pCityPlot)
			{
				iHave += pLoopGroup->getNumUnits();
			}
		}
		if (iHave >= iNeed || (iHave > 0 && bOnlyEmpty))
		{
			continue;
		}
		if (pHere != NULL && iHere - 1 < ((iHave == 0) ? iKeepEmpty : iKeep))
		{
			continue;
		}
		int iPathTurns;
		if (!generatePath(pCityPlot, 0, true, &iPathTurns) || iPathTurns > ((iHave == 0) ? 6 : 4))
		{
			continue;
		}
		// Zwischenhalt nicht neben staerkeren Feinden
		CvPlot* pEndPlot = getPathEndTurnPlot();
		if (pEndPlot != NULL && pEndPlot != pCityPlot && !pEndPlot->isCity()
			&& kOwner.AI_getEnemyPlotStrength(pEndPlot, 1, false, false) > pSend->currEffectiveStr(pEndPlot, NULL))
		{
			continue;
		}
		int iValue = 100 + (iNeed - iHave) * 20 + ((iHave == 0) ? 50 : 0) - iPathTurns * 10;
		if (iValue > iBestValue)
		{
			iBestValue = iValue;
			pBestCity = pLoopCity;
			iBestHave = iHave;
			iBestNeed = iNeed;
			iBestPath = iPathTurns;
		}
	}
	if (pBestCity == NULL)
	{
		return false;
	}

	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s NEUE STADT %s bei %d,%d: %s von %d,%d geht als Verteidiger, %d Runden, Grund: vor %d Runden uebernommen, %d von %d Verteidigern da oder unterwegs", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pBestCity->getName().GetCString()).c_str(),
			pBestCity->getX_INLINE(), pBestCity->getY_INLINE(), GC.getUnitInfo(pSend->getUnitType()).getType(), getX_INLINE(), getY_INLINE(), iBestPath, GC.getGameINLINE().getGameTurn() - pBestCity->getGameTurnAcquired(), iBestHave, iBestNeed);
	}

	if (pSend != this)
	{
		pSend->joinGroup(NULL);
	}
	pSend->AI_setUnitAIType(UNITAI_CITY_DEFENSE);
	CvPlot* pTarget = pBestCity->plot();
	CvPlot* pStart = pSend->plot();
	IDInfo kSend = pSend->getIDInfo();
	pSend->getGroup()->pushMission(MISSION_MOVE_TO, pTarget->getX_INLINE(), pTarget->getY_INLINE(), 0, false, false, MISSIONAI_GUARD_CITY, pTarget);
	// kam sie nicht vom Fleck, Runde beenden, damit sie nicht endlos neu losgeschickt wird
	pSend = ::getUnit(kSend);
	if (pSend != NULL && pSend->plot() == pStart && pSend->canMove() && pSend->getGroup()->headMissionQueueNode() == NULL)
	{
		pSend->getGroup()->pushMission(MISSION_SKIP);
	}
	// nur diese Gruppe selbst hat einen Auftrag, der Rest eines Stapels macht normal weiter
	return (iNumUnits == 1);
}

// 7.23 sichtbarer Feind kann eine schutzlose Einheit auf diesem Feld naechste Runde erreichen
// Nur Einheiten, keine Grenzen. Feld mit eigenem Verteidiger gilt als sicher
// Gibt den Feind zurueck, NULL wenn sicher
// Garnison einer Barbarenstadt zaehlt nur direkt daneben, sie hielt sonst 179 von 209 Wartezeilen auf
static CvUnit* PAEGetCartThreat(const CvUnit* pCart, CvPlot* pPlot)
{
	if (pPlot->getNumDefenders(pCart->getOwnerINLINE()) > 0)
	{
		return NULL;
	}
	const int iRange = 3;
	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(pPlot->getX_INLINE(), pPlot->getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot->area() != pPlot->area() || !pLoopPlot->isVisible(pCart->getTeam(), false))
			{
				continue;
			}
			int iDist = stepDistance(pPlot->getX_INLINE(), pPlot->getY_INLINE(), pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE());
			if (iDist > 1 && pLoopPlot->isCity() && pLoopPlot->getOwnerINLINE() == BARBARIAN_PLAYER)
			{
				continue;
			}
			CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
			while (pUnitNode != NULL)
			{
				CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
				pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
				if (pLoopUnit != NULL && pLoopUnit->isEnemy(pCart->getTeam()) && pLoopUnit->canAttack() && !pLoopUnit->isInvisible(pCart->getTeam(), false))
				{
					int iReach = pLoopUnit->baseMoves() + (pLoopPlot->isValidRoute(pLoopUnit) ? 1 : 0);
					if (iReach >= iDist)
					{
						return pLoopUnit;
					}
				}
			}
		}
	}
	return NULL;
}

// 7.23 Goldkarren zur naechsten Hauptstadt oder Provinzhauptstadt, immer nur ein Rundenziel, damit jede Runde neu geprueft wird
// Bei Gefahr in der Stadt warten, unterwegs in die naechste eigene Stadt. Die Gutschrift macht Python AI_unitUpdate
void CvUnitAI::AI_treasureMove()
{
	PROFILE_FUNC();

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());
	CvCity* pHere = plot()->getPlotCity();
	bool bInCity = (pHere != NULL && pHere->getOwnerINLINE() == getOwnerINLINE());

	// Durchgang 0 und 1: Regierungssitz, erst sicherer Weg, dann beliebiger Weg. 2: naechste eigene Stadt
	CvPlot* pBestPlot = NULL;
	int iBestFlags = 0;
	CvUnit* pThreat = NULL;
	CvPlot* pThreatStop = NULL;
	for (int iPass = 0; iPass < 3 && pBestPlot == NULL; iPass++)
	{
		if (iPass == 2 && bInCity)
		{
			break;
		}
		int iFlags = (iPass == 0) ? 0 : MOVE_IGNORE_DANGER;
		int iBestTurns = MAX_INT;
		int iLoop;
		for (CvCity* pLoopCity = kOwner.firstCity(&iLoop); pLoopCity != NULL; pLoopCity = kOwner.nextCity(&iLoop))
		{
			if (pLoopCity->area() != area() || atPlot(pLoopCity->plot()))
			{
				continue;
			}
			if (iPass < 2 && !pLoopCity->isCapital() && !pLoopCity->isGovernmentCenter())
			{
				continue;
			}
			int iPathTurns;
			if (generatePath(pLoopCity->plot(), iFlags, true, &iPathTurns) && iPathTurns < iBestTurns)
			{
				iBestTurns = iPathTurns;
				pBestPlot = getPathEndTurnPlot();
				iBestFlags = iFlags;
			}
		}
		if (pBestPlot != NULL && iPass < 2)
		{
			CvUnit* pEnemy = PAEGetCartThreat(this, pBestPlot);
			if (pEnemy != NULL)
			{
				pThreat = pEnemy;
				pThreatStop = pBestPlot;
				pBestPlot = NULL;
			}
		}
	}

	if (pBestPlot != NULL && !atPlot(pBestPlot))
	{
		getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), iBestFlags);
		return;
	}

	if (pThreat != NULL && bInCity && PAE_AI_LOG_ON(2) && PAEAILogOncePerTurn(getOwnerINLINE(), plot(), 4))
	{
		PAEAILog("%s GOLDKARREN wartet in %s, Grund: Feind am Weg zum Regierungssitz, %s von %s bei %d,%d%s, Zwischenhalt %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), PAEAILogName(pHere->getName().GetCString()).c_str(),
			GC.getUnitInfo(pThreat->getUnitType()).getType(), PAEAILogPlayer(pThreat->getOwnerINLINE()).c_str(), pThreat->getX_INLINE(), pThreat->getY_INLINE(), pThreat->plot()->isCity() ? " in einer Stadt" : "",
			pThreatStop->getX_INLINE(), pThreatStop->getY_INLINE());
	}
	getGroup()->pushMission(MISSION_SKIP);
}

// 7.24 Koeder: Feld ausserhalb von Staedten nur mit wehrlosen Einheiten, zB Sklave oder Ramme
// Die KI holt sie nur mit mindestens 2 Bewegungspunkten, noch in dieser Runde und mit Restbewegung zum Verlassen des Feldes
// Barbaren ausgenommen
bool CvUnitAI::AI_isBaitPlot(const CvPlot* pPlot) const
{
	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || pPlot->isWater() || pPlot->isCity())
	{
		return false;
	}

	const CvUnit* pBait = NULL;
	CLLNode<IDInfo>* pUnitNode = pPlot->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pPlot->nextUnitNode(pUnitNode);
		if (pLoopUnit == NULL || !isEnemy(pLoopUnit->getTeam(), pPlot) || pLoopUnit->isInvisible(getTeam(), false))
		{
			continue;
		}
		// Rammen und Haendler haben Kampfstaerke, koennen aber nicht angreifen und sind Beute
		if (pLoopUnit->canDefend() && !(pLoopUnit->isOnlyDefensive() && pLoopUnit->getUnitInfo().getUnitCaptureClassType() != NO_UNITCLASS))
		{
			return false;
		}
		pBait = pLoopUnit;
	}
	if (pBait == NULL)
	{
		return false;
	}

	int iPathTurns = 0;
	if (getGroup()->maxMoves() >= 2 * GC.getMOVE_DENOMINATOR() && generatePath(pPlot, 0, true, &iPathTurns) && iPathTurns <= 1)
	{
		FAStarNode* pNode = getPathLastNode();
		if (pNode != NULL && pNode->m_iData1 > 0)
		{
			return false;
		}
	}

	if (PAE_AI_LOG_ON(2) && PAEAILogOncePerTurn(getOwnerINLINE(), pPlot, 15))
	{
		PAEAILog("%s KOEDER %s bei %d,%d laesst %s bei %d,%d stehen, Grund: danach keine Bewegung zum Verlassen des Feldes", PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getX_INLINE(), getY_INLINE(), GC.getUnitInfo(pBait->getUnitType()).getType(), pPlot->getX_INLINE(), pPlot->getY_INLINE());
	}
	return true;
}

// PAE 7.23 Beute einsammeln: Feld ohne Verteidiger mit feindlicher Einheit, die man erbeuten kann
// zB Strandgut wird zum Goldkarren und sperrt sonst das Feld. Nur wenn diese Runde erreichbar
bool CvUnitAI::AI_grabLoot(int iRange)
{
	PROFILE_FUNC();

	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || !canMove() || !canAttack() || isNoCapture())
	{
		return false;
	}
	if (getTransportUnit() != NULL || plot()->isWater())
	{
		return false;
	}

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());

	// letzten Verteidiger einer bedrohten Stadt nicht abziehen
	if (plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		int iDefenders = plot()->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE());
		if (iDefenders <= getGroup()->getNumUnits() && kOwner.AI_getPlotDanger(plot(), 2) > 0)
		{
			return false;
		}
	}

	CvPlot* pBestPlot = NULL;
	CvUnit* pBestLoot = NULL;
	int iBestValue = 0;

	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || atPlot(pLoopPlot) || pLoopPlot->isWater() || pLoopPlot->isCity() || pLoopPlot->isFighting() || PAEPlotAttackPending(pLoopPlot, getOwnerINLINE())) // 7.23 kein zweiter Angreifer waehrend Kampf oder Kampfpause
			{
				continue;
			}
			if (!pLoopPlot->isVisibleEnemyUnit(this) || pLoopPlot->isVisibleEnemyDefender(this))
			{
				continue;
			}

			int iLoot = 0;
			CvUnit* pLoot = NULL;
			CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
			while (pUnitNode != NULL)
			{
				CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
				pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
				if (pLoopUnit != NULL && isEnemy(pLoopUnit->getTeam(), pLoopPlot) && !pLoopUnit->canDefend() && !pLoopUnit->isInvisible(getTeam(), false))
				{
					if (pLoopUnit->getCaptureUnitType(getCivilizationType()) != NO_UNIT)
					{
						iLoot++;
						pLoot = pLoopUnit;
					}
				}
			}
			if (iLoot == 0)
			{
				continue;
			}

			// keine Falle: Feld darf nicht bedroht sein
			if (kOwner.AI_getPlotDanger(pLoopPlot, 1) > 0)
			{
				continue;
			}

			int iPathTurns;
			if (!generatePath(pLoopPlot, 0, true, &iPathTurns) || iPathTurns > 1 || AI_isBaitPlot(pLoopPlot)) // 7.24 kein Koeder
			{
				continue;
			}

			int iValue = iLoot * 100;
			iValue -= (std::max(abs(iDX), abs(iDY))) * 10;
			// eigenes Land zuerst freimachen
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
			{
				iValue += 50;
			}
			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				pBestPlot = pLoopPlot;
				pBestLoot = pLoot;
			}
		}
	}

	if (pBestPlot == NULL)
	{
		return false;
	}

	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s BEUTE %s bei %d,%d holt %s bei %d,%d", PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getX_INLINE(), getY_INLINE(), GC.getUnitInfo(pBestLoot->getUnitType()).getType(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	}

	getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	return true;
}

// PAE 7.23 Grenzpluendern: Verbesserung auf einem Feld eines Kriegsgegners, das an eigenes Gebiet grenzt,
// sofort mit 1 oder 2 Einheiten pluendern, Bonusressourcen zuerst (strategische am meisten).
// Nur Feld ohne Feindeinheit, diese Runde erreichbar, keine Falle (AI_isPreyTrap), je Feld nur eine Gruppe.
// Stadtverteidiger nur, wenn die Stadt genug Verteidiger behaelt und nicht bedroht ist
bool CvUnitAI::AI_pillageBorder(int iRange)
{
	PROFILE_FUNC();

	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || !canMove() || isCargo() || plot()->isWater())
	{
		return false;
	}
	if (getGroup()->getNumUnits() > 2)
	{
		return false;
	}
	switch (AI_getUnitAIType())
	{
	case UNITAI_ATTACK:
	case UNITAI_ATTACK_CITY:
	case UNITAI_COLLATERAL:
	case UNITAI_PILLAGE:
	case UNITAI_RESERVE:
	case UNITAI_COUNTER:
	case UNITAI_CITY_COUNTER:
	case UNITAI_CITY_DEFENSE:
		break;
	default:
		return false;
	}
	CvTeamAI& kTeam = GET_TEAM(getTeam());
	if (kTeam.getAtWarCount(true) == 0)
	{
		return false;
	}

	CvPlayerAI& kOwner = GET_PLAYER(getOwnerINLINE());

	// Stadt nicht entbloessen
	if (plot()->isCity() && plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		CvCity* pCity = plot()->getPlotCity();
		int iDefenders = plot()->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE());
		if (iDefenders - getGroup()->getNumUnits() < std::max(1, pCity->AI_minDefenders()))
		{
			return false;
		}
		if (AI_getUnitAIType() == UNITAI_CITY_DEFENSE && kOwner.AI_getPlotDanger(plot(), 2) > 0)
		{
			return false;
		}
	}
	else if (AI_getUnitAIType() == UNITAI_CITY_DEFENSE)
	{
		return false;
	}

	CvPlot* pBestPlot = NULL;
	CvPlot* pBestMovePlot = NULL;
	int iBestValue = 0;
	bool bBestBonus = false;

	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || pLoopPlot->isWater() || pLoopPlot->isCity() || !pLoopPlot->isOwned() || pLoopPlot->isBarbarian())
			{
				continue;
			}
			if (pLoopPlot->getImprovementType() == NO_IMPROVEMENT || !isEnemy(pLoopPlot->getTeam(), pLoopPlot) || !canPillage(pLoopPlot))
			{
				continue;
			}
			if (pLoopPlot->isVisibleEnemyUnit(this) || pLoopPlot->area() != area())
			{
				continue;
			}
			// direkt an der Grenze: ein Nachbarfeld gehoert unserem Team
			bool bBorder = false;
			for (int iDir = 0; iDir < NUM_DIRECTION_TYPES && !bBorder; iDir++)
			{
				CvPlot* pAdj = plotDirection(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), (DirectionTypes)iDir);
				bBorder = (pAdj != NULL && pAdj->getTeam() == getTeam());
			}
			if (!bBorder)
			{
				continue;
			}
			if (kOwner.AI_plotTargetMissionAIs(pLoopPlot, MISSIONAI_PILLAGE, getGroup()) > 0)
			{
				continue;
			}

			int iPathTurns = 0;
			if (!atPlot(pLoopPlot))
			{
				if (!generatePath(pLoopPlot, 0, true, &iPathTurns) || iPathTurns > 1)
				{
					continue;
				}
			}
			if (AI_isPreyTrap(pLoopPlot, NULL, 2))
			{
				continue;
			}

			int iValue = 100 + AI_pillageValue(pLoopPlot, 0);
			BonusTypes eBonus = pLoopPlot->getBonusType(getTeam());
			if (eBonus != NO_BONUS)
			{
				iValue += 200;
				if (GC.getBonusInfo(eBonus).getAIObjective() > 0)
				{
					iValue += 100;
				}
			}
			iValue -= std::max(abs(iDX), abs(iDY)) * 10;
			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				pBestPlot = pLoopPlot;
				pBestMovePlot = atPlot(pLoopPlot) ? pLoopPlot : getPathEndTurnPlot();
				bBestBonus = (eBonus != NO_BONUS);
			}
		}
	}

	if (pBestPlot == NULL || pBestMovePlot == NULL)
	{
		return false;
	}

	if (PAE_AI_LOG_ON(1))
	{
		BonusTypes eBonus = pBestPlot->getBonusType(getTeam());
		PAEAILog("%s GRENZPLUENDERN %s (%d Einheiten) %s %s bei %d,%d von %s, Grund: an unserer Grenze, %s, Wert %d",
			PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getGroup()->getNumUnits(),
			atPlot(pBestPlot) ? "pluendert" : "zieht zu", GC.getImprovementInfo(pBestPlot->getImprovementType()).getType(),
			pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), PAEAILogPlayer(pBestPlot->getOwnerINLINE()).c_str(),
			bBestBonus ? GC.getBonusInfo(eBonus).getType() : "keine Ressource", iBestValue);
	}

	if (atPlot(pBestPlot))
	{
		getGroup()->pushMission(MISSION_PILLAGE, -1, -1, 0, false, false, MISSIONAI_PILLAGE, pBestPlot);
		return true;
	}
	if (atPlot(pBestMovePlot))
	{
		return false;
	}
	getGroup()->pushMission(MISSION_MOVE_TO, pBestMovePlot->getX_INLINE(), pBestMovePlot->getY_INLINE(), 0, false, false, MISSIONAI_PILLAGE, pBestPlot);
	return true;
}

// PAE 7.23 Falle: kann nach dem Angriff eine feindliche Einheit in Reichweite uns gefaehrlich werden
// Geprueft werden alle sichtbaren feindlichen Angreifer um das Ziel und um unsere Stadt ausser dem Opfer
bool CvUnitAI::AI_isPreyTrap(const CvPlot* pTarget, const CvUnit* pVictim, int iRange) const
{
	// eigene Kraft nach dem Kampf geschaetzt mit 80 Prozent
	int iSumStr = 0;
	int iBox = iRange + plotDistance(getX_INLINE(), getY_INLINE(), pTarget->getX_INLINE(), pTarget->getY_INLINE());
	for (int iDX = -iBox; iDX <= iBox; iDX++)
	{
		for (int iDY = -iBox; iDY <= iBox; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || !pLoopPlot->isVisible(getTeam(), false))
			{
				continue;
			}
			if (plotDistance(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), pTarget->getX_INLINE(), pTarget->getY_INLINE()) > iRange
				&& plotDistance(pLoopPlot->getX_INLINE(), pLoopPlot->getY_INLINE(), getX_INLINE(), getY_INLINE()) > iRange)
			{
				continue;
			}
			CLLNode<IDInfo>* pUnitNode = pLoopPlot->headUnitNode();
			while (pUnitNode != NULL)
			{
				CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
				pUnitNode = pLoopPlot->nextUnitNode(pUnitNode);
				if (pLoopUnit == NULL || pLoopUnit == pVictim || !pLoopUnit->canAttack() || pLoopUnit->getDomainType() != DOMAIN_LAND)
				{
					continue;
				}
				if (!isEnemy(pLoopUnit->getTeam(), pLoopPlot) || pLoopUnit->isInvisible(getTeam(), false))
				{
					continue;
				}
				int iTheirStr = pLoopUnit->currCombatStr(NULL, NULL);
				int iOurStr = (currCombatStr(pTarget, pLoopUnit) * 80) / 100;
				// ein einzelner Gegner ist fast so stark wie wir
				if (iTheirStr * 100 >= iOurStr * 80)
				{
					return true;
				}
				iSumStr += iTheirStr;
				// mehrere schwache zusammen
				if (iSumStr * 100 >= iOurStr * 150)
				{
					return true;
				}
			}
		}
	}
	return false;
}

// PAE 7.23 Ein Verteidiger in der eigenen Stadt greift eine schwache Feindeinheit in der Naehe an
// Nur einzeln, nur bei hoher Siegchance, nur wenn ein anderer Verteidiger bleibt und keine Falle droht
bool CvUnitAI::AI_huntNearCity(int iRange, int iMinOdds)
{
	PROFILE_FUNC();

	if (isHuman() || isBarbarian() || getDomainType() != DOMAIN_LAND || !canMove() || !canAttack())
	{
		return false;
	}
	if (!plot()->isCity() || plot()->getOwnerINLINE() != getOwnerINLINE() || getGroup()->getNumUnits() != 1)
	{
		return false;
	}
	// mindestens ein anderer Verteidiger bleibt in der Stadt
	if (plot()->plotCount(PUF_canDefend, -1, -1, getOwnerINLINE()) < 2)
	{
		return false;
	}
	// nur fast unverletzt ausruecken
	if (getDamage() * 100 > maxHitPoints() * 20)
	{
		return false;
	}

	CvPlot* pBestPlot = NULL;
	CvUnit* pBestVictim = NULL;
	int iBestValue = 0;
	int iBestOdds = 0;
	int iBestKill = 0, iBestDeath = 0, iBestDmg = 0; // 7.23 PAE-Prognose fuer das Log

	for (int iDX = -iRange; iDX <= iRange; iDX++)
	{
		for (int iDY = -iRange; iDY <= iRange; iDY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iDX, iDY);
			if (pLoopPlot == NULL || atPlot(pLoopPlot) || pLoopPlot->isWater() || pLoopPlot->isCity() || pLoopPlot->isFighting() || PAEPlotAttackPending(pLoopPlot, getOwnerINLINE())) // 7.23 kein zweiter Angreifer waehrend Kampf oder Kampfpause
			{
				continue;
			}
			if (!pLoopPlot->isVisibleEnemyDefender(this))
			{
				continue;
			}
			CvUnit* pVictim = pLoopPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), this, true);
			if (pVictim == NULL)
			{
				continue;
			}

			int iPathTurns;
			if (!generatePath(pLoopPlot, 0, true, &iPathTurns) || iPathTurns > 1 || AI_isBaitPlot(pLoopPlot)) // 7.24 kein Koeder
			{
				continue;
			}

			int iOdds = getGroup()->AI_attackOdds(pLoopPlot, true);
			int iKill = iOdds, iDeath = 100 - iOdds, iDefDmg = 0, iAttDmg = 0;
			if (PAEisRoundCombat())
			{
				// 7.23 PAE-Kampfrunden: kaum Todesrisiko und Gegner sterben oder deutlich schwaechen,
				// ohne Toetung bleibt der Angreifer in der Stadt
				PAEpredictCombat(this, pVictim, pLoopPlot, iKill, iDeath, iDefDmg, iAttDmg);
				if (iDeath > 10 || (iKill < 40 && iDefDmg < 20))
				{
					continue;
				}
				iOdds = iKill + iDefDmg / 2;
			}
			else if (iOdds < iMinOdds)
			{
				continue;
			}

			if (AI_isPreyTrap(pLoopPlot, pVictim, 2))
			{
				continue;
			}

			int iValue = iOdds;
			// eigenes Land, Pluenderer und Beute zuerst
			if (pLoopPlot->getOwnerINLINE() == getOwnerINLINE())
			{
				iValue += 30;
			}
			if (pLoopPlot->getImprovementType() != NO_IMPROVEMENT)
			{
				iValue += 20;
			}
			iValue -= std::max(abs(iDX), abs(iDY)) * 10;
			if (iValue > iBestValue)
			{
				iBestValue = iValue;
				iBestOdds = iOdds;
				iBestKill = iKill;
				iBestDeath = iDeath;
				iBestDmg = iDefDmg;
				pBestPlot = pLoopPlot;
				pBestVictim = pVictim;
			}
		}
	}

	if (pBestPlot == NULL)
	{
		return false;
	}

	if (PAE_AI_LOG_ON(1))
	{
		// 7.23 mit Einheiten-ID und Zahl der Feinde auf dem Feld, um Mehrfachangriffe zu erkennen
		PAEAILog("%s JAGD %s (ID %d) aus Stadt bei %d,%d greift %s bei %d,%d an, Chance %d (Toetung %d, Schaden %d, Tod %d), Verteidiger auf Feld %d", PAEAILogPlayer(getOwnerINLINE()).c_str(), GC.getUnitInfo(getUnitType()).getType(), getID(), getX_INLINE(), getY_INLINE(), GC.getUnitInfo(pBestVictim->getUnitType()).getType(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), iBestOdds, iBestKill, iBestDmg, iBestDeath, pBestPlot->getNumVisibleEnemyDefenders(this));
	}

	// 7.23 Diagnose nur bei Nachbarfeld, sonst ist es erst ein Zug
	bool bAdjacent = (plotDistance(getX_INLINE(), getY_INLINE(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE()) == 1);
	CvPlot* pFromPlot = plot();
	PlayerTypes eOwner = getOwnerINLINE();
	int iOwnBefore = pFromPlot->plotCount(PUF_isPlayer, eOwner);
	int iDefBefore = PAEAttackCountDefenders(pBestPlot, eOwner);
	getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
	if (bAdjacent && PAE_AI_LOG_ON(1) && !PAEAttackStarted(pFromPlot, pBestPlot, eOwner, iOwnBefore, iDefBefore))
	{
		PAEAILog("%s ANGRIFF ausgeblieben: JAGD auf %d,%d von %d,%d, %s", PAEAILogPlayer(eOwner).c_str(), pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE(), pFromPlot->getX_INLINE(), pFromPlot->getY_INLINE(), PAEAttackBlockInfo(pFromPlot, pBestPlot, eOwner).c_str());
	}
	return true;
}

bool CvUnitAI::AI_choke(int iRange)
{
	CvPlot* pBestPlot = NULL;
	int iBestValue = 0;
	for (int iX = -iRange; iX <= iRange; iX++)
	{
		for (int iY = -iRange; iY <= iRange; iY++)
		{
			CvPlot* pLoopPlot = plotXY(getX_INLINE(), getY_INLINE(), iX, iY);
			if (pLoopPlot != NULL)
			{
				if (isEnemy(pLoopPlot->getTeam()))
				{
					CvCity* pWorkingCity = pLoopPlot->getWorkingCity();
					if ((pWorkingCity != NULL) && (pWorkingCity->getTeam() == pLoopPlot->getTeam()))
					{
						int iValue = -15;
						if (pLoopPlot->getBonusType(getTeam()) != NO_BONUS)
						{
							iValue += GET_PLAYER(pLoopPlot->getOwnerINLINE()).AI_bonusVal(pLoopPlot->getBonusType(), 0);
						}
						
						iValue += pLoopPlot->getYield(YIELD_PRODUCTION) * 10;
						iValue += pLoopPlot->getYield(YIELD_FOOD) * 10;
						iValue += pLoopPlot->getYield(YIELD_COMMERCE) * 5;
						
						if (noDefensiveBonus())
						{
							iValue *= std::max(0, ((baseCombatStr() * 120) - GC.getGame().getBestLandUnitCombat()));
						}
						else
						{
							iValue *= pLoopPlot->defenseModifier(getTeam(), false);
						}
						
						if (iValue > 0)
						{
							iValue *= 10;
							
							iValue /= std::max(1, (pLoopPlot->getNumDefenders(getOwnerINLINE()) + ((pLoopPlot == plot()) ? 0 : 1)));
							
							if (generatePath(pLoopPlot))
							{
								pBestPlot = getPathEndTurnPlot();
								iBestValue = iValue;
							}
						}
					}
				}
			}
		}
	}
	if (pBestPlot != NULL)
	{
		if (atPlot(pBestPlot))
		{
			getGroup()->pushMission(MISSION_SKIP);
			return true;
		}
		else
		{
			getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX(), pBestPlot->getY());
			return true;
		}
	}
	
		
	
	return false;
}

bool CvUnitAI::AI_solveBlockageProblem(CvPlot* pDestPlot, bool bDeclareWar)
{
	FAssert(pDestPlot != NULL);
	

	if (pDestPlot != NULL)
	{
		FAStarNode* pStepNode;
		
		CvPlot* pSourcePlot = plot();

		if (gDLL->getFAStarIFace()->GeneratePath(&GC.getStepFinder(), pSourcePlot->getX_INLINE(), pSourcePlot->getY_INLINE(), pDestPlot->getX_INLINE(), pDestPlot->getY_INLINE(), false, 0, true))
		{
			pStepNode = gDLL->getFAStarIFace()->GetLastNode(&GC.getStepFinder());

			while (pStepNode != NULL)
			{
				CvPlot* pStepPlot = GC.getMapINLINE().plotSorenINLINE(pStepNode->m_iX, pStepNode->m_iY);
				if (canMoveOrAttackInto(pStepPlot) && generatePath(pStepPlot, 0, true))
				{
					if (bDeclareWar && pStepNode->m_pPrev != NULL)
					{
						CvPlot* pPlot = GC.getMapINLINE().plotSorenINLINE(pStepNode->m_pPrev->m_iX, pStepNode->m_pPrev->m_iY);
						if (pPlot->getTeam() != NO_TEAM)
						{
							if (!canMoveInto(pPlot, true, true))
							{
								if (!isPotentialEnemy(pPlot->getTeam(), pPlot))
								{
									CvTeamAI& kTeam = GET_TEAM(getTeam());
									if (kTeam.canDeclareWar(pPlot->getTeam()))
									{
										WarPlanTypes eWarPlan = WARPLAN_LIMITED;
										WarPlanTypes eExistingWarPlan = kTeam.AI_getWarPlan(pDestPlot->getTeam());
										if (eExistingWarPlan != NO_WARPLAN)
										{
											if ((eExistingWarPlan == WARPLAN_TOTAL) || (eExistingWarPlan == WARPLAN_PREPARING_TOTAL))
											{
												eWarPlan = WARPLAN_TOTAL;
											}
											
											if (!kTeam.isAtWar(pDestPlot->getTeam()))
											{
												kTeam.AI_setWarPlan(pDestPlot->getTeam(), NO_WARPLAN);
											}
										}
										kTeam.AI_setWarPlan(pPlot->getTeam(), eWarPlan, true);
										return (AI_targetCity());
									}
								}
							}
						}
					}
					if (pStepPlot->isVisibleEnemyUnit(this))
					{
						FAssert(canAttack());
						CvPlot* pBestPlot = pStepPlot;
						//To prevent puppeteering attempt to barge through
						//if quite close
						if (getPathLastNode()->m_iData2 > 3)
						{
							pBestPlot = getPathEndTurnPlot();
						}

						FAssert(!atPlot(pBestPlot));
						getGroup()->pushMission(MISSION_MOVE_TO, pBestPlot->getX_INLINE(), pBestPlot->getY_INLINE());
						return true;						
					}
				}
				pStepNode = pStepNode->m_pParent;
			}
		}
	}
	
	return false;
}

int CvUnitAI::AI_calculatePlotWorkersNeeded(CvPlot* pPlot, BuildTypes eBuild)
{
	//int iBuildTime = pPlot->getBuildTime(eBuild) - pPlot->getBuildProgress(eBuild); // BTS
	int iBuildTime = pPlot->getBuildTime(eBuild, getTeam()) - pPlot->getBuildProgress(eBuild); // PAE (Iron Bonus)
	int iWorkRate = workRate(true);
	
	if (iWorkRate <= 0)
	{
		FAssert(false);
		return 1;
	}
	int iTurns = iBuildTime / iWorkRate;
	
	if (iBuildTime > (iTurns * iWorkRate))
	{
		iTurns++;
	}
	
	int iNeeded = std::max(1, (iTurns + 2) / 3);
	
	if (pPlot->getBonusType() != NO_BONUS)
	{
		iNeeded *= 2;		
	}
	return iNeeded;
	
}

bool CvUnitAI::AI_canGroupWithAIType(UnitAITypes eUnitAI) const
{
	if (eUnitAI != AI_getUnitAIType())
	{
		switch (eUnitAI)
		{
		case (UNITAI_ATTACK_CITY):
			if (plot()->isCity() && (GC.getGame().getGameTurn() - plot()->getPlotCity()->getGameTurnAcquired()) <= 1)
			{
				return false;
			}
			break;
		default:
			break;
		}
	}

	return true;
}



bool CvUnitAI::AI_allowGroup(const CvUnit* pUnit, UnitAITypes eUnitAI) const
{
	CvSelectionGroup* pGroup = pUnit->getGroup();
	CvPlot* pPlot = pUnit->plot();

	if (pUnit == this)
	{
		return false;
	}

	if (!pUnit->isGroupHead())
	{
		return false;
	}

	if (pGroup == getGroup())
	{
		return false;
	}

	if (pUnit->isCargo())
	{
		return false;
	}

	if (pUnit->AI_getUnitAIType() != eUnitAI)
	{
		return false;
	}

	switch (pGroup->AI_getMissionAIType())
	{
	case MISSIONAI_GUARD_CITY:
		// do not join groups that are guarding cities
		// intentional fallthrough
	case MISSIONAI_LOAD_SETTLER:
	case MISSIONAI_LOAD_ASSAULT:
	case MISSIONAI_LOAD_SPECIAL:
		// do not join groups that are loading into transports (we might not fit and get stuck in loop forever)
		return false;
		break;
	default:
		break;
	}

	if (pGroup->getActivityType() == ACTIVITY_HEAL)
	{
		// do not attempt to join groups which are healing this turn
		// (healing is cleared every turn for automated groups, so we know we pushed a heal this turn)
		return false;
	}

	if (!canJoinGroup(pPlot, pGroup))
	{
		return false;
	}

	if (eUnitAI == UNITAI_SETTLE)
	{
		if (GET_PLAYER(getOwnerINLINE()).AI_getAnyPlotDanger(pPlot, 3))
		{
			return false;
		}
	}
	else if (eUnitAI == UNITAI_ASSAULT_SEA)
	{
		if (!pGroup->hasCargo())
		{
			return false;
		}
	}

	if ((getGroup()->getHeadUnitAI() == UNITAI_CITY_DEFENSE))
	{
		if (plot()->isCity() && (plot()->getTeam() == getTeam()) && plot()->getBestDefender(getOwnerINLINE())->getGroup() == getGroup())
		{
			return false;
		}
	}

	if (plot()->getOwnerINLINE() == getOwnerINLINE())
	{
		CvPlot* pTargetPlot = pGroup->AI_getMissionAIPlot();

		if (pTargetPlot != NULL)
		{
			if (pTargetPlot->isOwned())
			{
				if (isPotentialEnemy(pTargetPlot->getTeam(), pTargetPlot))
				{
					//Do not join groups which have debarked on an offensive mission
					return false;
				}
			}
		}
	}

	if (pUnit->getInvisibleType() != NO_INVISIBLE)
	{
		if (getInvisibleType() == NO_INVISIBLE)
		{
			return false;
		}
	}

	return true;
}


void CvUnitAI::read(FDataStreamBase* pStream)
{
	CvUnit::read(pStream);

	uint uiFlag=0;
	pStream->Read(&uiFlag);	// flags for expansion

	pStream->Read(&m_iBirthmark);

	pStream->Read((int*)&m_eUnitAIType);
	pStream->Read(&m_iAutomatedAbortTurn);
}


void CvUnitAI::write(FDataStreamBase* pStream)
{
	CvUnit::write(pStream);

	uint uiFlag=0;
	pStream->Write(uiFlag);		// flag for expansion

	pStream->Write(m_iBirthmark);

	pStream->Write(m_eUnitAIType);
	pStream->Write(m_iAutomatedAbortTurn);
}

// Private Functions...
