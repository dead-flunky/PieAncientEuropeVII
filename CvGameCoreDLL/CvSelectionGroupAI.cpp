// selectionGroupAI.cpp

#include "CvGameCoreDLL.h"
#include "CvSelectionGroupAI.h"
#include "CvPlayerAI.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvTeamAI.h"
#include "CvDLLEntityIFaceBase.h"
#include "CvGameCoreUtils.h"
#include "PAEAILog.h"
#include "FProfiler.h"
#include "CVInfos.h"

// Public Functions...

CvSelectionGroupAI::CvSelectionGroupAI()
{
	AI_reset();
}


CvSelectionGroupAI::~CvSelectionGroupAI()
{
	AI_uninit();
}


void CvSelectionGroupAI::AI_init()
{
	AI_reset();

	//--------------------------------
	// Init other game data
}


void CvSelectionGroupAI::AI_uninit()
{
}


void CvSelectionGroupAI::AI_reset()
{
	AI_uninit();

	m_iMissionAIX = INVALID_PLOT_COORD;
	m_iMissionAIY = INVALID_PLOT_COORD;

	m_bForceSeparate = false;

	m_eMissionAIType = NO_MISSIONAI;

	m_missionAIUnit.reset();

	m_bGroupAttack = false;
	m_iGroupAttackX = -1;
	m_iGroupAttackY = -1;
}


void CvSelectionGroupAI::AI_separate()
{
	CLLNode<IDInfo>* pEntityNode;
	CvUnit* pLoopUnit;

	pEntityNode = headUnitNode();

	while (pEntityNode != NULL)
	{
		pLoopUnit = ::getUnit(pEntityNode->m_data);
		pEntityNode = nextUnitNode(pEntityNode);

		pLoopUnit->joinGroup(NULL);
		if (pLoopUnit->plot()->getTeam() == getTeam())
		{
			pLoopUnit->getGroup()->pushMission(MISSION_SKIP);
		}
	}
}

void CvSelectionGroupAI::AI_seperateNonAI(UnitAITypes eUnitAI)
{
	CLLNode<IDInfo>* pEntityNode;
	CvUnit* pLoopUnit;

	pEntityNode = headUnitNode();

	while (pEntityNode != NULL)
	{
		pLoopUnit = ::getUnit(pEntityNode->m_data);
		pEntityNode = nextUnitNode(pEntityNode);
		if (pLoopUnit->AI_getUnitAIType() != eUnitAI)
		{
			pLoopUnit->joinGroup(NULL);
			if (pLoopUnit->plot()->getTeam() == getTeam())
			{
				pLoopUnit->getGroup()->pushMission(MISSION_SKIP);
			}
		}
	}
}

void CvSelectionGroupAI::AI_seperateAI(UnitAITypes eUnitAI)
{
	CLLNode<IDInfo>* pEntityNode;
	CvUnit* pLoopUnit;

	pEntityNode = headUnitNode();

	while (pEntityNode != NULL)
	{
		pLoopUnit = ::getUnit(pEntityNode->m_data);
		pEntityNode = nextUnitNode(pEntityNode);
		if (pLoopUnit->AI_getUnitAIType() == eUnitAI)
		{
			pLoopUnit->joinGroup(NULL);
			if (plot()->getTeam() == getTeam())
			{
				pLoopUnit->getGroup()->pushMission(MISSION_SKIP);
			}
		}
	}
}



// 7.23 Gruppen auf dem Sammelfeld: Besitzer und Gruppen-ID -> Runde und Stadtfeld, nicht im Spielstand
static std::map<std::pair<int, int>, std::pair<int, int> > s_mapPAEGathered;

// Returns true if the group has become busy...
// 7.23 Stadtversorgung: eine KI-Gruppe, die mit Bewegung uebrig in einer ueberfuellten eigenen Stadt bleiben wuerde,
// zieht auf ein Nachbarfeld, wenn die Stadt ohne sie verteidigt ist und keine Gefahr droht
static void PAELeaveFullCity(CvSelectionGroupAI* pGroup)
{
	if (pGroup->isHuman() || GET_PLAYER(pGroup->getOwnerINLINE()).isBarbarian())
	{
		return;
	}
	CvUnit* pHead = pGroup->getHeadUnit();
	if (pHead == NULL || pHead->getDomainType() != DOMAIN_LAND || pHead->isCargo() || pHead->isDelayedDeath())
	{
		return;
	}
	CvPlot* pPlot = pGroup->plot();
	CvCity* pCity = (pPlot != NULL) ? pPlot->getPlotCity() : NULL;
	if (pCity == NULL || pCity->getOwnerINLINE() != pGroup->getOwnerINLINE())
	{
		return;
	}
	if (pGroup->headMissionQueueNode() != NULL || !pGroup->canAllMove())
	{
		return;
	}
	// 7.23 nur jede 3. Runde nachsehen, ob die Stadt zu voll ist
	if (!PAECitySupplyCheckTurn(pCity))
	{
		return;
	}
	int iLimit = PAECitySupplyLimit(pCity);
	int iUnits = PAECitySupplyUnits(pCity);
	if (iUnits <= iLimit)
	{
		return;
	}
	int iMilitary = 0;
	CLLNode<IDInfo>* pUnitNode = pGroup->headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = pGroup->nextUnitNode(pUnitNode);
		if (pLoopUnit == NULL)
		{
			continue;
		}
		// Stadtwachen bleiben
		if (pLoopUnit->AI_isCityAIType())
		{
			return;
		}
		if (pLoopUnit->isMilitaryHappiness())
		{
			iMilitary++;
		}
	}
	if (iMilitary == 0)
	{
		return;
	}
	if (!pCity->AI_isDefended())
	{
		return;
	}
	CvPlot* pTarget = PAECityGatherPlot(pCity);
	if (pTarget == pPlot)
	{
		return;
	}
	// 7.23 ein schwacher Feind in der Naehe haelt die Gruppe nicht mehr in der vollen Stadt, dort verlor sie jede Runde 30 Prozent
	if (GET_PLAYER(pGroup->getOwnerINLINE()).AI_getAnyPlotDanger(pPlot, 2, false)
		&& GET_PLAYER(pGroup->getOwnerINLINE()).AI_getEnemyPlotStrength(pPlot, 2, false, false) * 130 > pGroup->AI_sumStrength(NULL, DOMAIN_LAND) * 100)
	{
		return;
	}
	int iPathTurns = 0;
	if (!pGroup->generatePath(pPlot, pTarget, 0, false, &iPathTurns) || iPathTurns > 1)
	{
		return;
	}

	// 7.23 nur Einheiten, die zur Versorgung zaehlen, und nur so viele wie noetig
	// Heraion: 11 Rammboecke zogen fuer 1 bis 2 Soldaten mit hinaus
	int iExcess = iUnits - iLimit;
	CvSelectionGroup* pMoveGroup = pGroup;
	int iMoving = pGroup->getNumUnits();
	if (iMilitary < pGroup->getNumUnits() || iMilitary > iExcess)
	{
		CvUnit* pNewHead = NULL;
		iMoving = 0;
		pUnitNode = pGroup->headUnitNode();
		while (pUnitNode != NULL && iMoving < iExcess)
		{
			CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = pGroup->nextUnitNode(pUnitNode);
			if (pLoopUnit == NULL || !pLoopUnit->isMilitaryHappiness())
			{
				continue;
			}
			if (pNewHead == NULL)
			{
				pLoopUnit->joinGroup(NULL);
				pNewHead = pLoopUnit;
			}
			else
			{
				pLoopUnit->joinGroup(pNewHead->getGroup());
			}
			iMoving++;
		}
		if (pNewHead == NULL)
		{
			return;
		}
		pMoveGroup = pNewHead->getGroup();
	}

	if (PAE_AI_LOG_ON(1))
	{
		PAEAILog("%s VERSORGUNG %s voll, %d von %d Einheiten: %d von %d Einheiten der Gruppe %s ziehen nach %d,%d", PAEAILogPlayer(pGroup->getOwnerINLINE()).c_str(), PAEAILogName(pCity->getName().GetCString()).c_str(),
			iUnits, iLimit, iMoving, iMoving + ((pMoveGroup == pGroup) ? 0 : pGroup->getNumUnits()), GC.getUnitInfo(pMoveGroup->getHeadUnit()->getUnitType()).getType(), pTarget->getX_INLINE(), pTarget->getY_INLINE());
	}
	pMoveGroup->clearMissionQueue();
	pMoveGroup->setActivityType(ACTIVITY_AWAKE);
	pMoveGroup->pushMission(MISSION_MOVE_TO, pTarget->getX_INLINE(), pTarget->getY_INLINE());
	pMoveGroup->pushMission(MISSION_SKIP, -1, -1, 0, true);
	s_mapPAEGathered[std::make_pair((int)pMoveGroup->getOwnerINLINE(), pMoveGroup->getID())] =
		std::make_pair(GC.getGameINLINE().getGameTurn(), GC.getMapINLINE().plotNumINLINE(pCity->getX_INLINE(), pCity->getY_INLINE()));
}

// 7.23 Gruppe, die wegen voller Stadt auf das Sammelfeld gezogen ist, bleibt dort bis zu 10 Runden,
// solange die Stadt sonst wieder ueberfuellt waere und keine Gefahr, kein Kriegsplan und kein Barbarenzug sie braucht
// vorher holte die normale KI sie in der naechsten Runde zurueck, Heraion: alle 2 Runden hin und her
static bool PAEHoldGatherPlot(CvSelectionGroupAI* pGroup)
{
	std::map<std::pair<int, int>, std::pair<int, int> >::iterator it = s_mapPAEGathered.find(std::make_pair((int)pGroup->getOwnerINLINE(), pGroup->getID()));
	if (it == s_mapPAEGathered.end())
	{
		return false;
	}
	int iTurn = GC.getGameINLINE().getGameTurn();
	CvPlot* pCityPlot = GC.getMapINLINE().plotByIndexINLINE(it->second.second);
	CvCity* pCity = (pCityPlot != NULL) ? pCityPlot->getPlotCity() : NULL;
	CvPlayerAI& kOwner = GET_PLAYER(pGroup->getOwnerINLINE());
	bool bHold = (iTurn - it->second.first <= 10 && pCity != NULL && pCity->getOwnerINLINE() == pGroup->getOwnerINLINE());
	bHold = bHold && pGroup->headMissionQueueNode() == NULL && pGroup->plot() == PAECityGatherPlot(pCity);
	bHold = bHold && !kOwner.AI_getAnyPlotDanger(pGroup->plot(), 2, false);
	// 7.23 Krieg gibt nur frei, wenn das Gebiet angreift oder dafuer sammelt, vorher hob jeder Kriegsplan den Halt auf, Ithomea jede Runde hin und her
	if (bHold)
	{
		AreaAITypes eAreaAI = pGroup->area()->getAreaAIType(pGroup->getTeam());
		bHold = (eAreaAI != AREAAI_OFFENSIVE && eAreaAI != AREAAI_MASSING);
	}
	bHold = bHold && kOwner.AI_getBarbCampaignTarget() == NULL;
	if (bHold)
	{
		int iGroupUnits = 0;
		for (CLLNode<IDInfo>* pNode = pGroup->headUnitNode(); pNode != NULL; pNode = pGroup->nextUnitNode(pNode))
		{
			CvUnit* pLoopUnit = ::getUnit(pNode->m_data);
			if (pLoopUnit != NULL && pLoopUnit->isMilitaryHappiness())
			{
				iGroupUnits++;
			}
		}
		bHold = (PAECitySupplyUnits(pCity) + iGroupUnits > PAECitySupplyLimit(pCity));
	}
	if (!bHold)
	{
		s_mapPAEGathered.erase(it);
	}
	return bHold;
}

bool CvSelectionGroupAI::AI_update()
{
	PAE_PROFILE_SCOPE("Gruppe AI_update"); // 7.19.2 Zeitmessung
	CLLNode<IDInfo>* pEntityNode;
	CvUnit* pLoopUnit;
	bool bDead;
	bool bFollow;

	PROFILE("CvSelectionGroupAI::AI_update");

	FAssert(getOwnerINLINE() != NO_PLAYER);

	if (!AI_isControlled())
	{
		return false;
	}

	if (getNumUnits() == 0)
	{
		return false;
	}

	if (isForceUpdate())
	{
		clearMissionQueue(); // XXX ???
		setActivityType(ACTIVITY_AWAKE);
		setForceUpdate(false);

		// if we are in the middle of attacking with a stack, cancel it
		AI_cancelGroupAttack();
	}

	// 7.23 auf dem Sammelfeld neben voller Stadt bleiben
	if (!isHuman() && !m_bGroupAttack && PAEHoldGatherPlot(this))
	{
		pushMission(MISSION_SKIP);
		// nur zurueck, wenn der Halt gegriffen hat, sonst normale KI, keine Endlosrunde
		if (!readyToMove())
		{
			return (isBusy() || isCargoBusy());
		}
	}

	//FAssert(!(GET_PLAYER(getOwnerINLINE()).isAutoMoves()));

	int iTempHack = 0; // XXX

	bDead = false;

	// ===== PAE ===========
	int iTempHackLimit = 80;
	CvUnit* pHeadUnit = getHeadUnit();
	if (pHeadUnit != NULL)
	{
		switch (pHeadUnit->AI_getUnitAIType())
		{
			// Worker: hoch komplex
			case UNITAI_WORKER:
			case UNITAI_WORKER_SEA:
				iTempHackLimit = 100;
				break;

			// Belagerer: Bombard-Loop
			case UNITAI_ATTACK_CITY:
			case UNITAI_COLLATERAL:
				iTempHackLimit = 90;
				break;

			// Angriffs-AI: mittel
			case UNITAI_ATTACK:
			case UNITAI_PILLAGE:
				iTempHackLimit = 70;
				break;

			// Scouts & einfache Verteidiger: sehr niedrig
			case UNITAI_EXPLORE:
			case UNITAI_EXPLORE_SEA:
			case UNITAI_CITY_DEFENSE:
			case UNITAI_RESERVE:
				iTempHackLimit = 40;
				break;

			// Siedler & Transport: sehr hoch
			case UNITAI_SETTLE:
			case UNITAI_SETTLER_SEA:
			case UNITAI_ASSAULT_SEA:
			case UNITAI_ESCORT_SEA:
				iTempHackLimit = 120;
				break;

			default:
				iTempHackLimit = 80;
				break;
		}
	}
	// ==== PAE ====


	bool bFailedAlreadyFighting = false;
	// PAE: Stillstand und Hin-und-her der KI erkennen (siehe unten bei AI_update)
	int iNoProgress = 0;
	int iPrevX = -1;
	int iPrevY = -1;
	int iPrevID = -1;
	// PAE end
	while ((m_bGroupAttack && !bFailedAlreadyFighting) || readyToMove())
	{
		iTempHack++;

		// ==== PAE ====
		// BTS: iTempHack > 100 for all
		if (iTempHack > iTempHackLimit)
		{
			//FAssert(false);
			CvUnit* pHeadUnit = getHeadUnit();
			if (NULL != pHeadUnit)
			{
				if (GC.getLogging())
				{
					TCHAR szOut[1024];
					CvWString szTempString;
					getUnitAIString(szTempString, pHeadUnit->AI_getUnitAIType());
					sprintf(szOut, "Unit stuck in loop: %S(%S)[%d, %d] (%S)\n", pHeadUnit->getName().GetCString(), GET_PLAYER(pHeadUnit->getOwnerINLINE()).getName(),
						pHeadUnit->getX_INLINE(), pHeadUnit->getY_INLINE(), szTempString.GetCString());
					gDLL->messageControlLog(szOut);
				}
				
				pHeadUnit->finishMoves();
			}
			break;
		}
		// ==== PAE ====

		// if we want to force the group to attack, force another attack
		if (m_bGroupAttack)
		{			
			m_bGroupAttack = false;

			groupAttack(m_iGroupAttackX, m_iGroupAttackY, MOVE_DIRECT_ATTACK, bFailedAlreadyFighting);
		}
		// else pick AI action
		else
		{
			CvUnit* pHeadUnit = getHeadUnit();

			if (pHeadUnit == NULL || pHeadUnit->isDelayedDeath())
			{
				break;
			}

			resetPath();

			// BTS
			/*
			if (pHeadUnit->AI_update())
			{
				// AI_update returns true when we should abort the loop and wait until next slice
				break;
			}
			*/

			// PAE
			int iStartX = pHeadUnit->getX_INLINE();
			int iStartY = pHeadUnit->getY_INLINE();
			int iStartMoves = pHeadUnit->getMoves();
			int iStartID = pHeadUnit->getID();

			if (pHeadUnit->AI_update())
			{
				// AI_update returns true when we should abort the loop and wait until next slice
				break;
			}

			// PAE: Kein Fortschritt (gleiches Feld, gleiche Bewegungspunkte) oder Hin-und-her (zurueck auf dem Feld von vor zwei Schritten) -> Zug beenden statt bis zum Schleifenlimit
			pHeadUnit = getHeadUnit();
			if (pHeadUnit != NULL && pHeadUnit->getID() == iStartID && !pHeadUnit->isDelayedDeath() && headMissionQueueNode() == NULL && readyToMove())
			{
				if (pHeadUnit->at(iStartX, iStartY) && pHeadUnit->getMoves() == iStartMoves)
				{
					iNoProgress++;
				}
				else if (iPrevID == iStartID && pHeadUnit->at(iPrevX, iPrevY))
				{
					iNoProgress = 3;
				}
				else
				{
					iNoProgress = 0;
				}

				if (iNoProgress >= 3)
				{
					pHeadUnit->finishMoves();
					break;
				}
			}
			iPrevX = iStartX;
			iPrevY = iStartY;
			iPrevID = iStartID;
			// PAE end

		}

		if (doDelayedDeath())
		{
			bDead = true;
			break;
		}

		// if no longer group attacking, and force separate is true, then bail, decide what to do after group is split up
		// (UnitAI of head unit may have changed)
		if (!m_bGroupAttack && AI_isForceSeparate())
		{
			AI_separate();	// pointers could become invalid...
			return true;
		}

	}

	if (!bDead)
	{
		if (!isHuman())
		{
			bFollow = false;

			// if we not group attacking, then check for follow action
			if (!m_bGroupAttack)
			{
				pEntityNode = headUnitNode();

				while ((pEntityNode != NULL) && readyToMove(true))
				{
					pLoopUnit = ::getUnit(pEntityNode->m_data);
					pEntityNode = nextUnitNode(pEntityNode);

					if (pLoopUnit->canMove())
					{
						resetPath();

						if (pLoopUnit->AI_follow())
						{
							bFollow = true;
							break;
						}
					}
				}
			}

			if (doDelayedDeath())
			{
				bDead = true;
			}

			if (!bDead)
			{
				if (!bFollow && readyToMove(true))
				{
					pushMission(MISSION_SKIP);
				}
				// 7.23 nicht in einer ueberfuellten Stadt stehen bleiben
				PAELeaveFullCity(this);
			}
		}
	}

	if (bDead)
	{
		return true;
	}

	return (isBusy() || isCargoBusy());
}


// Returns attack odds out of 100 (the higher, the better...)
int CvSelectionGroupAI::AI_attackOdds(const CvPlot* pPlot, bool bPotentialEnemy) const
{
	CvUnit* pAttacker;

	FAssert(getOwnerINLINE() != NO_PLAYER);

	if (pPlot->getBestDefender(NO_PLAYER, getOwnerINLINE(), NULL, !bPotentialEnemy, bPotentialEnemy) == NULL)
	{
		return 100;
	}
	
	int iOdds = 0;
	pAttacker = AI_getBestGroupAttacker(pPlot, bPotentialEnemy, iOdds);

	if (pAttacker == NULL)
	{
		return 0;
	}

	return iOdds;
}


CvUnit* CvSelectionGroupAI::AI_getBestGroupAttacker(const CvPlot* pPlot, bool bPotentialEnemy, int& iUnitOdds, bool bForce, bool bNoBlitz) const
{
	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	CvUnit* pBestUnit;
	int iPossibleTargets;
	int iValue;
	int iBestValue;
	int iOdds;
	int iBestOdds;

	iBestValue = 0;
	iBestOdds = 0;
	pBestUnit = NULL;

	pUnitNode = headUnitNode();

	bool bIsHuman = (pUnitNode != NULL) ? GET_PLAYER(::getUnit(pUnitNode->m_data)->getOwnerINLINE()).isHuman() : true;
			
	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = nextUnitNode(pUnitNode);

		if (!pLoopUnit->isDead())
		{
			bool bCanAttack = false;
			if (pLoopUnit->getDomainType() == DOMAIN_AIR)
			{
				bCanAttack = pLoopUnit->canAirAttack();
			}
			else
			{
				bCanAttack = pLoopUnit->canAttack();

				if (bCanAttack && bNoBlitz && pLoopUnit->isBlitz() && pLoopUnit->isMadeAttack())
				{
					bCanAttack = false;
				}
			}

			if (bCanAttack)
			{
				if (bForce || pLoopUnit->canMove())
				{
					if (bForce || pLoopUnit->canMoveInto(pPlot, /*bAttack*/ true, /*bDeclareWar*/ bPotentialEnemy))
					{
						iOdds = pLoopUnit->AI_attackOdds(pPlot, bPotentialEnemy);
						
						iValue = iOdds;
						FAssertMsg(iValue > 0, "iValue is expected to be greater than 0");

						if (pLoopUnit->collateralDamage() > 0)
						{
							iPossibleTargets = std::min((pPlot->getNumVisibleEnemyDefenders(pLoopUnit) - 1), pLoopUnit->collateralDamageMaxUnits());

							if (iPossibleTargets > 0)
							{
								iValue *= (100 + ((pLoopUnit->collateralDamage() * iPossibleTargets) / 5));
								iValue /= 100;
							}
						}

						// 7.19.2 KI Angriffsreihenfolge Belagerung, Fernkampf, Rueckzug zu Fuss, Rueckzug beritten, Nahkampf
						if (!bIsHuman)
						{
							static UnitCombatTypes eSiege = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_SIEGE");
							static UnitCombatTypes eArcher = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_ARCHER");
							static UnitCombatTypes eMounted = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_MOUNTED");
							static UnitCombatTypes eChariot = (UnitCombatTypes)PAE_INFO_TYPE("UNITCOMBAT_CHARIOT");
							UnitCombatTypes eCombat = pLoopUnit->getUnitCombatType();
							bool bMounted = (eCombat == eMounted || eCombat == eChariot);
							if (eCombat == eSiege)
							{
								iValue = iValue * 130 / 100;
							}
							else if (eCombat == eArcher || pLoopUnit->airRange() > 0)
							{
								iValue = iValue * 125 / 100;
							}
							else if (pLoopUnit->withdrawalProbability() > 0 && !bMounted)
							{
								iValue = iValue * 120 / 100;
							}
							else if (pLoopUnit->withdrawalProbability() > 0)
							{
								iValue = iValue * 110 / 100;
							}
						}

						// 7.22 Lead From Behind: Siegchance nach Wert der Einheit anpassen, Zuschlaege von oben bleiben erhalten
						if (GC.getLFBEnable())
						{
							iValue = pLoopUnit->LFBgetValueAdjustedOdds(iOdds * 10, false) + (iValue - iOdds) * 10;
						}

						// if non-human, prefer the last unit that has the best value (so as to avoid splitting the group)
						if (iValue > iBestValue || (!bIsHuman && iValue > 0 && iValue == iBestValue))
						{
							iBestValue = iValue;
							iBestOdds = iOdds;
							pBestUnit = pLoopUnit;
						}
					}
				}
			}
		}
	}

	iUnitOdds = iBestOdds;
	return pBestUnit;
}

CvUnit* CvSelectionGroupAI::AI_getBestGroupSacrifice(const CvPlot* pPlot, bool bPotentialEnemy, bool bForce, bool bNoBlitz) const
{
	int iBestValue = 0;
	CvUnit* pBestUnit = NULL;

	CLLNode<IDInfo>* pUnitNode = headUnitNode();
	while (pUnitNode != NULL)
	{
		CvUnit* pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = nextUnitNode(pUnitNode);

		if (!pLoopUnit->isDead())
		{
			bool bCanAttack = false;
			if (pLoopUnit->getDomainType() == DOMAIN_AIR)
			{
				bCanAttack = pLoopUnit->canAirAttack();
			}
			else
			{
				bCanAttack = pLoopUnit->canAttack();

				if (bCanAttack && bNoBlitz && pLoopUnit->isBlitz() && pLoopUnit->isMadeAttack())
				{
					bCanAttack = false;
				}
			}

			if (bCanAttack)
			{
				if (bForce || pLoopUnit->canMove())
				{
					if (bForce || pLoopUnit->canMoveInto(pPlot, true))
					{
                        int iValue = pLoopUnit->AI_sacrificeValue(pPlot);
						FAssertMsg(iValue > 0, "iValue is expected to be greater than 0");

						// we want to pick the last unit of highest value, so pick the last unit with a good value
						if (iValue >= iBestValue)
						{
							iBestValue = iValue;
							pBestUnit = pLoopUnit;
						}
					}
				}
			}
		}
	}

	return pBestUnit;
}

// Returns ratio of strengths of stacks times 100
// (so 100 is even ratio, numbers over 100 mean this group is more powerful than the stack on a plot)
int CvSelectionGroupAI::AI_compareStacks(const CvPlot* pPlot, bool bPotentialEnemy, bool bCheckCanAttack, bool bCheckCanMove) const
{
	FAssert(pPlot != NULL);

	int	compareRatio;
	DomainTypes eDomainType = getDomainType();

	// if not aircraft, then choose based on the plot, not the head unit (mainly for transport carried units)
	if (eDomainType != DOMAIN_AIR)
	{
		if (pPlot->isWater())
			eDomainType = DOMAIN_SEA;
		else
			eDomainType = DOMAIN_LAND;

	}

	compareRatio = AI_sumStrength(pPlot, eDomainType, bCheckCanAttack, bCheckCanMove);
	compareRatio *= 100;

	PlayerTypes eOwner = getOwnerINLINE();
	if (eOwner == NO_PLAYER)
	{
		eOwner = getHeadOwner();
	}
	FAssert(eOwner != NO_PLAYER);
	
	int defenderSum = pPlot->AI_sumStrength(NO_PLAYER, getOwnerINLINE(), eDomainType, true, !bPotentialEnemy, bPotentialEnemy);
	compareRatio /= std::max(1, defenderSum);

	return compareRatio;
}

int CvSelectionGroupAI::AI_sumStrength(const CvPlot* pAttackedPlot, DomainTypes eDomainType, bool bCheckCanAttack, bool bCheckCanMove) const
{
	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;
	int	strSum = 0;

	pUnitNode = headUnitNode();

	while (pUnitNode != NULL)
	{
		pLoopUnit = ::getUnit(pUnitNode->m_data);
		pUnitNode = nextUnitNode(pUnitNode);

		if (!pLoopUnit->isDead())
		{
			bool bCanAttack = false;
			if (pLoopUnit->getDomainType() == DOMAIN_AIR)
				bCanAttack = pLoopUnit->canAirAttack();
			else
				bCanAttack = pLoopUnit->canAttack();

			if (!bCheckCanAttack || bCanAttack)
			{
				if (!bCheckCanMove || pLoopUnit->canMove())
					if (!bCheckCanMove || pAttackedPlot == NULL || pLoopUnit->canMoveInto(pAttackedPlot, /*bAttack*/ true, /*bDeclareWar*/ true))
						if (eDomainType == NO_DOMAIN || pLoopUnit->getDomainType() == eDomainType)
							strSum += pLoopUnit->currEffectiveStr(pAttackedPlot, pLoopUnit);
			}
		}
	}

	return strSum;
}

void CvSelectionGroupAI::AI_queueGroupAttack(int iX, int iY)
{
	m_bGroupAttack = true;

	m_iGroupAttackX = iX;
	m_iGroupAttackY = iY;
}

inline void CvSelectionGroupAI::AI_cancelGroupAttack()
{
	m_bGroupAttack = false;
}

inline bool CvSelectionGroupAI::AI_isGroupAttack()
{
	return m_bGroupAttack;
}

bool CvSelectionGroupAI::AI_isControlled()
{
	return (!isHuman() || isAutomated());
}


bool CvSelectionGroupAI::AI_isDeclareWar(const CvPlot* pPlot)
{
	FAssert(getHeadUnit() != NULL);

	if (isHuman())
	{
		return false;
	}
	else
	{
		bool bLimitedWar = false;
		if (pPlot != NULL)
		{
			TeamTypes ePlotTeam = pPlot->getTeam();
			if (ePlotTeam != NO_TEAM)
			{
				WarPlanTypes eWarplan = GET_TEAM(getTeam()).AI_getWarPlan(ePlotTeam);
				if (eWarplan == WARPLAN_LIMITED)
				{
					bLimitedWar = true;
				}
			}
		}

		CvUnit* pHeadUnit = getHeadUnit();

		if (pHeadUnit != NULL)
		{
			switch (pHeadUnit->AI_getUnitAIType())
			{
			case UNITAI_UNKNOWN:
			case UNITAI_ANIMAL:
			case UNITAI_SETTLE:
			case UNITAI_WORKER:
				break;
			case UNITAI_ATTACK_CITY:
			case UNITAI_ATTACK_CITY_LEMMING:
				return true;
				break;

			case UNITAI_ATTACK:
			case UNITAI_COLLATERAL:
			case UNITAI_PILLAGE:
				if (bLimitedWar)
				{
					return true;
				}
				break;
				
			case UNITAI_PARADROP:
			case UNITAI_RESERVE:
			case UNITAI_COUNTER:
			case UNITAI_CITY_DEFENSE:
			case UNITAI_CITY_COUNTER:
			case UNITAI_CITY_SPECIAL:
			case UNITAI_EXPLORE:
			case UNITAI_MISSIONARY:
			case UNITAI_PROPHET:
			case UNITAI_ARTIST:
			case UNITAI_SCIENTIST:
			case UNITAI_GENERAL:
			case UNITAI_MERCHANT:
			case UNITAI_ENGINEER:
			case UNITAI_SPY:
			case UNITAI_ICBM:
			case UNITAI_WORKER_SEA:
				break;

			case UNITAI_ATTACK_SEA:
			case UNITAI_RESERVE_SEA:
			case UNITAI_ESCORT_SEA:
				if (bLimitedWar)
				{
					return true;
				}
				break;
			case UNITAI_EXPLORE_SEA:
				break;

			case UNITAI_ASSAULT_SEA:
				if (hasCargo())
				{
					return true;
				}
				break;

			case UNITAI_SETTLER_SEA:
			case UNITAI_MISSIONARY_SEA:
			case UNITAI_SPY_SEA:
			case UNITAI_CARRIER_SEA:
			case UNITAI_MISSILE_CARRIER_SEA:
			case UNITAI_PIRATE_SEA:
			case UNITAI_ATTACK_AIR:
			case UNITAI_DEFENSE_AIR:
			case UNITAI_CARRIER_AIR:
			case UNITAI_MISSILE_AIR:
				break;

			default:
				FAssert(false);
				break;
			}
		}
	}

	return false;
}


CvPlot* CvSelectionGroupAI::AI_getMissionAIPlot()
{
	return GC.getMapINLINE().plotSorenINLINE(m_iMissionAIX, m_iMissionAIY);
}


bool CvSelectionGroupAI::AI_isForceSeparate()
{
	return m_bForceSeparate;
}


void CvSelectionGroupAI::AI_makeForceSeparate()
{
	m_bForceSeparate = true;
}


// 7.23 nach gewollter Teilung des Stapels nicht in Einzelteile zerfallen
void CvSelectionGroupAI::AI_clearForceSeparate()
{
	m_bForceSeparate = false;
}


MissionAITypes CvSelectionGroupAI::AI_getMissionAIType()
{
	return m_eMissionAIType;
}


void CvSelectionGroupAI::AI_setMissionAI(MissionAITypes eNewMissionAI, CvPlot* pNewPlot, CvUnit* pNewUnit)
{
	m_eMissionAIType = eNewMissionAI;

	if (pNewPlot != NULL)
	{
		m_iMissionAIX = pNewPlot->getX_INLINE();
		m_iMissionAIY = pNewPlot->getY_INLINE();
	}
	else
	{
		m_iMissionAIX = INVALID_PLOT_COORD;
		m_iMissionAIY = INVALID_PLOT_COORD;
	}

	if (pNewUnit != NULL)
	{
		m_missionAIUnit = pNewUnit->getIDInfo();
	}
	else
	{
		m_missionAIUnit.reset();
	}
}


CvUnit* CvSelectionGroupAI::AI_getMissionAIUnit()
{
	return getUnit(m_missionAIUnit);
}

bool CvSelectionGroupAI::AI_isFull()
{
	CLLNode<IDInfo>* pUnitNode;
	CvUnit* pLoopUnit;

	if (getNumUnits() > 0)
	{
		UnitAITypes eUnitAI = getHeadUnitAI();
		// do two passes, the first pass, we ignore units with speical cargo
		int iSpecialCargoCount = 0;
		int iCargoCount = 0;
		
		// first pass, count but ignore special cargo units
		pUnitNode = headUnitNode();

		while (pUnitNode != NULL)
		{
			pLoopUnit = ::getUnit(pUnitNode->m_data);
			pUnitNode = nextUnitNode(pUnitNode);
			if (pLoopUnit->AI_getUnitAIType() == eUnitAI)
			{
				if (pLoopUnit->cargoSpace() > 0)
				{
					iCargoCount++;
				}

				if (pLoopUnit->specialCargo() != NO_SPECIALUNIT)
				{
					iSpecialCargoCount++;
				}
				else if (!(pLoopUnit->isFull()))
				{
					return false;
				}
			}
		}
		
		// if every unit in the group has special cargo, then check those, otherwise, consider ourselves full
		if (iSpecialCargoCount >= iCargoCount)
		{
			pUnitNode = headUnitNode();
			while (pUnitNode != NULL)
			{
				pLoopUnit = ::getUnit(pUnitNode->m_data);
				pUnitNode = nextUnitNode(pUnitNode);
				
				if (pLoopUnit->AI_getUnitAIType() == eUnitAI)
				{
					if (!(pLoopUnit->isFull()))
					{
						return false;
					}
				}
			}
		}

		return true;
	}

	return false;	
}


CvUnit* CvSelectionGroupAI::AI_ejectBestDefender(CvPlot* pDefendPlot)
{
	CLLNode<IDInfo>* pEntityNode;
	CvUnit* pLoopUnit;

	pEntityNode = headUnitNode();
	
	CvUnit* pBestUnit = NULL;
	int iBestUnitValue = 0;

	while (pEntityNode != NULL)
	{
		pLoopUnit = ::getUnit(pEntityNode->m_data);
		pEntityNode = nextUnitNode(pEntityNode);
		
		if (!pLoopUnit->noDefensiveBonus())
		{
			int iValue = pLoopUnit->currEffectiveStr(pDefendPlot, NULL) * 100;
			
			if (pDefendPlot->isCity(true, getTeam()))
			{
				iValue *= 100 + pLoopUnit->cityDefenseModifier();
				iValue /= 100;
			}

			iValue *= 100;
			iValue /= (100 + pLoopUnit->cityAttackModifier() + pLoopUnit->getExtraCityAttackPercent());
			
			iValue /= 2 + pLoopUnit->getLevel();
			
			if (iValue > iBestUnitValue)
			{
				iBestUnitValue = iValue;
				pBestUnit = pLoopUnit;
			}
		}
	}
	
	if (NULL != pBestUnit && getNumUnits() > 1)
	{
		pBestUnit->joinGroup(NULL);
	}
	
	return pBestUnit;
}


// Protected Functions...

void CvSelectionGroupAI::read(FDataStreamBase* pStream)
{
	CvSelectionGroup::read(pStream);

	uint uiFlag=0;
	pStream->Read(&uiFlag);	// flags for expansion

	pStream->Read(&m_iMissionAIX);
	pStream->Read(&m_iMissionAIY);

	pStream->Read(&m_bForceSeparate);

	pStream->Read((int*)&m_eMissionAIType);

	pStream->Read((int*)&m_missionAIUnit.eOwner);
	pStream->Read(&m_missionAIUnit.iID);

	pStream->Read(&m_bGroupAttack);
	pStream->Read(&m_iGroupAttackX);
	pStream->Read(&m_iGroupAttackY);
}


void CvSelectionGroupAI::write(FDataStreamBase* pStream)
{
	CvSelectionGroup::write(pStream);

	uint uiFlag=0;
	pStream->Write(uiFlag);		// flag for expansion

	pStream->Write(m_iMissionAIX);
	pStream->Write(m_iMissionAIY);

	pStream->Write(m_bForceSeparate);

	pStream->Write(m_eMissionAIType);

	pStream->Write(m_missionAIUnit.eOwner);
	pStream->Write(m_missionAIUnit.iID);

	pStream->Write(m_bGroupAttack);
	pStream->Write(m_iGroupAttackX);
	pStream->Write(m_iGroupAttackY);
}

// Private Functions...
