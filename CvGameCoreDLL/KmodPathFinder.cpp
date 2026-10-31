// 7.19.2 Wegsuche nach K-Mod 1.46 von karadoc, fuer PAE angepasst

#include "CvGameCoreDLL.h"
#include "KmodPathFinder.h"
#include "CvGameCoreUtils.h"
#include "CvSelectionGroup.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvUnit.h"
#include "CvInfos.h"

int KmodPathFinder::s_iAdmissibleBaseWeight = 1;
int KmodPathFinder::s_iAdmissibleScaledWeight = 1;

CvPathSettings::CvPathSettings() :
	pGroup(NULL),
	iFlags(0),
	iHeuristicWeight(1),
	iDestX(-1),
	iDestY(-1)
{
}

// 7.19.2 kleinste moegliche Kosten je Schritt aus den Strassen, damit die Schaetzung nie zu hoch ist
void KmodPathFinder::InitHeuristicWeights()
{
	s_iAdmissibleBaseWeight = GC.getMOVE_DENOMINATOR() / 2;
	s_iAdmissibleScaledWeight = GC.getMOVE_DENOMINATOR() / 2;
	for (int iRoute = 0; iRoute < GC.getNumRouteInfos(); iRoute++)
	{
		const CvRouteInfo& kInfo = GC.getRouteInfo((RouteTypes)iRoute);
		int iCost = kInfo.getMovementCost();
		for (int iTech = 0; iTech < GC.getNumTechInfos(); iTech++)
		{
			if (kInfo.getTechMovementChange(iTech) < 0)
			{
				iCost += kInfo.getTechMovementChange(iTech);
			}
		}
		s_iAdmissibleBaseWeight = std::min(s_iAdmissibleBaseWeight, iCost);
		s_iAdmissibleScaledWeight = std::min(s_iAdmissibleScaledWeight, kInfo.getFlatMovementCost());
	}
}

int KmodPathFinder::MinimumStepCost(int iBaseMoves)
{
	return std::max(1, std::min(s_iAdmissibleBaseWeight, iBaseMoves * s_iAdmissibleScaledWeight));
}

KmodPathFinder::KmodPathFinder() :
	m_pNodeData(NULL),
	m_piGeneration(NULL),
	m_iGeneration(1),
	m_iGroupID(-1),
	m_iGroupOwner(-1),
	m_iGroupUnits(0),
	m_iStartX(-1),
	m_iStartY(-1),
	m_bDestAttack(false),
	m_pEndNode(NULL),
	m_iMapWidth(0),
	m_iMapHeight(0)
{
}

KmodPathFinder::~KmodPathFinder()
{
	free(m_pNodeData);
	free(m_piGeneration);
}

bool KmodPathFinder::ValidateNodeMap()
{
	if (!GC.getGameINLINE().isFinalInitialized())
	{
		return false;
	}

	int iWidth = GC.getMapINLINE().getGridWidthINLINE();
	int iHeight = GC.getMapINLINE().getGridHeightINLINE();
	if (iWidth != m_iMapWidth || iHeight != m_iMapHeight || m_pNodeData == NULL)
	{
		m_iMapWidth = iWidth;
		m_iMapHeight = iHeight;
		free(m_pNodeData);
		free(m_piGeneration);
		m_pNodeData = (FAStarNode*)malloc(sizeof(FAStarNode) * iWidth * iHeight);
		m_piGeneration = (int*)calloc(iWidth * iHeight, sizeof(int));
		m_iGeneration = 1;
		m_aOpenList.clear();
		m_pEndNode = NULL;
		m_iStartX = -1;
		m_iStartY = -1;
		InitHeuristicWeights();
	}
	return true;
}

// 7.19.2 Knoten aus einer alten Generation gilt als leer und wird erst hier geloescht
FAStarNode& KmodPathFinder::GetNode(int iX, int iY)
{
	int iIndex = iY * m_iMapWidth + iX;
	if (m_piGeneration[iIndex] != m_iGeneration)
	{
		memset(&m_pNodeData[iIndex], 0, sizeof(FAStarNode));
		m_piGeneration[iIndex] = m_iGeneration;
	}
	return m_pNodeData[iIndex];
}

void KmodPathFinder::Reset()
{
	m_aOpenList.clear();
	m_pEndNode = NULL;
	m_iStartX = -1;
	m_iStartY = -1;

	if (m_piGeneration == NULL)
	{
		return;
	}

	m_iGeneration++;
	if (m_iGeneration == MAX_INT)
	{
		memset(m_piGeneration, 0, sizeof(int) * m_iMapWidth * m_iMapHeight);
		m_iGeneration = 1;
	}
}

void KmodPathFinder::SetSettings(const CvSelectionGroup* pGroup, int iFlags)
{
	if (!ValidateNodeMap())
	{
		FAssertMsg(false, "Failed to validate node map for pathfinder.");
		m_kSettings.pGroup = NULL;
		return;
	}

	CvSelectionGroup* pNewGroup = const_cast<CvSelectionGroup*>(pGroup);

	int iWeight = 1;
	if (pNewGroup != NULL)
	{
		if (pNewGroup->getDomainType() == DOMAIN_SEA)
		{
			iWeight = GC.getMOVE_DENOMINATOR();
		}
		else
		{
			iWeight = MinimumStepCost(pNewGroup->baseMoves());
		}
	}

	// 7.19.2 Direktangriff aendert die Wegsuche nicht
	int iRelevantFlags = ~MOVE_DIRECT_ATTACK;

	if (m_kSettings.pGroup != pNewGroup
		|| (pNewGroup != NULL && (pNewGroup->getID() != m_iGroupID || pNewGroup->getOwnerINLINE() != m_iGroupOwner || pNewGroup->getNumUnits() != m_iGroupUnits))
		|| (m_kSettings.iFlags & iRelevantFlags) != (iFlags & iRelevantFlags)
		|| m_kSettings.iHeuristicWeight != iWeight)
	{
		Reset();
	}

	m_kSettings.pGroup = pNewGroup;
	m_kSettings.iFlags = iFlags;
	m_kSettings.iHeuristicWeight = iWeight;
	m_iGroupID = (pNewGroup != NULL) ? pNewGroup->getID() : -1;
	m_iGroupOwner = (pNewGroup != NULL) ? pNewGroup->getOwnerINLINE() : -1;
	m_iGroupUnits = (pNewGroup != NULL) ? pNewGroup->getNumUnits() : 0;
}

// 7.19.2 Ziel mit sichtbarem Feind, dort zaehlen die Angriffskosten wie in BTS
bool KmodPathFinder::IsAttackDest(int iX, int iY) const
{
	CvSelectionGroup* pGroup = m_kSettings.pGroup;
	if (!pGroup->AI_isControlled())
	{
		return false;
	}

	CvUnit* pHeadUnit = pGroup->getHeadUnit();
	if (pHeadUnit == NULL)
	{
		return false;
	}

	return GC.getMapINLINE().plotSorenINLINE(iX, iY)->isVisibleEnemyDefender(pHeadUnit);
}

bool KmodPathFinder::GeneratePath(int iX1, int iY1, int iX2, int iY2)
{
	PROFILE_FUNC();

	m_pEndNode = NULL;

	if (m_kSettings.pGroup == NULL)
	{
		return false;
	}

	if (iX1 != m_iStartX || iY1 != m_iStartY)
	{
		Reset();
	}

	bool bRecalcHeuristics = false;
	bool bDestAttack = IsAttackDest(iX2, iY2);

	if (iX2 != m_kSettings.iDestX || iY2 != m_kSettings.iDestY)
	{
		// 7.19.2 Angriffskosten haengen am Ziel, dann passen die gespeicherten Kosten nicht mehr
		if (m_bDestAttack || bDestAttack)
		{
			Reset();
		}
		bRecalcHeuristics = true;
	}

	m_iStartX = iX1;
	m_iStartY = iY1;
	m_kSettings.iDestX = iX2;
	m_kSettings.iDestY = iY2;
	m_bDestAttack = bDestAttack;

	if (!pathDestValid(iX2, iY2, &m_kSettings, NULL))
	{
		return false;
	}

	if (GetNode(iX1, iY1).m_bOnStack)
	{
		int iMoves = (m_kSettings.iFlags & MOVE_MAX_MOVES) ? m_kSettings.pGroup->maxMoves() : m_kSettings.pGroup->movesLeft();
		if (iMoves != GetNode(iX1, iY1).m_iData1)
		{
			Reset();
			m_iStartX = iX1;
			m_iStartY = iY1;
		}
	}

	if (!GetNode(iX1, iY1).m_bOnStack)
	{
		AddStartNode();
		bRecalcHeuristics = true;
	}

	if (GetNode(iX2, iY2).m_bOnStack)
	{
		m_pEndNode = &GetNode(iX2, iY2);
	}

	if (bRecalcHeuristics)
	{
		RebuildOpenList(true);
	}

	while (ProcessNode())
	{
	}

	return (m_pEndNode != NULL);
}

void KmodPathFinder::AddStartNode()
{
	FAStarNode* pStartNode = &GetNode(m_iStartX, m_iStartY);
	pStartNode->m_iX = m_iStartX;
	pStartNode->m_iY = m_iStartY;
	pathAdd(NULL, pStartNode, ASNC_INITIALADD, &m_kSettings, NULL);
	pStartNode->m_iKnownCost = 0;
	pStartNode->m_iHeuristicCost = 0;
	pStartNode->m_iTotalCost = 0;
	// 7.19.2 m_bOnStack heisst Knoten ist verbunden, FASTARLIST_OPEN ist 0 und taugt dafuer nicht
	pStartNode->m_eFAStarListType = FASTARLIST_OPEN;
	pStartNode->m_bOnStack = true;
	PushOpen(pStartNode);
}

void KmodPathFinder::PushOpen(FAStarNode* pNode)
{
	OpenEntry kEntry;
	kEntry.iCost = pNode->m_iTotalCost;
	kEntry.pNode = pNode;
	m_aOpenList.push_back(kEntry);
	std::push_heap(m_aOpenList.begin(), m_aOpenList.end(), OpenEntryGreater());

	// 7.19.2 veraltete Eintraege ab und zu entfernen
	if ((int)m_aOpenList.size() > 4 * m_iMapWidth * m_iMapHeight + 64)
	{
		RebuildOpenList(false);
	}
}

// 7.19.2 Eintrag ist gueltig, solange der Knoten offen ist und die Kosten noch stimmen
void KmodPathFinder::RebuildOpenList(bool bRecalcHeuristics)
{
	std::vector<OpenEntry> aNewList;
	aNewList.reserve(m_aOpenList.size());

	for (std::vector<OpenEntry>::iterator it = m_aOpenList.begin(); it != m_aOpenList.end(); ++it)
	{
		FAStarNode* pNode = it->pNode;
		if (pNode->m_eFAStarListType != FASTARLIST_OPEN || it->iCost != pNode->m_iTotalCost)
		{
			continue;
		}

		if (bRecalcHeuristics)
		{
			pNode->m_iHeuristicCost = m_kSettings.iHeuristicWeight * pathHeuristic(pNode->m_iX, pNode->m_iY, m_kSettings.iDestX, m_kSettings.iDestY);
			pNode->m_iTotalCost = pNode->m_iKnownCost + pNode->m_iHeuristicCost;
		}

		OpenEntry kEntry;
		kEntry.iCost = pNode->m_iTotalCost;
		kEntry.pNode = pNode;
		aNewList.push_back(kEntry);
	}

	m_aOpenList.swap(aNewList);
	std::make_heap(m_aOpenList.begin(), m_aOpenList.end(), OpenEntryGreater());
}

bool KmodPathFinder::ProcessNode()
{
	int iLimit = (m_pEndNode != NULL) ? m_pEndNode->m_iKnownCost : MAX_INT;
	FAStarNode* pParentNode = NULL;

	while (!m_aOpenList.empty())
	{
		OpenEntry kTop = m_aOpenList.front();
		FAStarNode* pTopNode = kTop.pNode;
		if (pTopNode->m_eFAStarListType == FASTARLIST_OPEN && kTop.iCost == pTopNode->m_iTotalCost)
		{
			if (kTop.iCost >= iLimit)
			{
				return false;
			}
			pParentNode = pTopNode;
		}
		std::pop_heap(m_aOpenList.begin(), m_aOpenList.end(), OpenEntryGreater());
		m_aOpenList.pop_back();

		if (pParentNode != NULL)
		{
			break;
		}
	}

	if (pParentNode == NULL)
	{
		return false;
	}

	pParentNode->m_eFAStarListType = FASTARLIST_CLOSED;

	for (int iI = 0; iI < NUM_DIRECTION_TYPES; iI++)
	{
		CvPlot* pAdjacentPlot = plotDirection(pParentNode->m_iX, pParentNode->m_iY, (DirectionTypes)iI);
		if (pAdjacentPlot == NULL)
		{
			continue;
		}

		int iX = pAdjacentPlot->getX_INLINE();
		int iY = pAdjacentPlot->getY_INLINE();

		if (pParentNode->m_pParent != NULL && pParentNode->m_pParent->m_iX == iX && pParentNode->m_pParent->m_iY == iY)
		{
			continue;
		}

		FAStarNode* pChildNode = &GetNode(iX, iY);
		bool bNewNode = !pChildNode->m_bOnStack;

		if (bNewNode)
		{
			pChildNode->m_iX = iX;
			pChildNode->m_iY = iY;
			pathAdd(pParentNode, pChildNode, ASNC_NEWADD, &m_kSettings, NULL);

			if (pathValid_join(pParentNode, pChildNode, m_kSettings.pGroup, m_kSettings.iFlags))
			{
				pChildNode->m_iKnownCost = MAX_INT;
				pChildNode->m_iHeuristicCost = m_kSettings.iHeuristicWeight * pathHeuristic(iX, iY, m_kSettings.iDestX, m_kSettings.iDestY);
				pChildNode->m_bOnStack = true;

				if (pathValid_source(pChildNode, m_kSettings.pGroup, m_kSettings.iFlags))
				{
					pChildNode->m_eFAStarListType = FASTARLIST_OPEN;
				}
				else
				{
					// 7.19.2 Sackgasse, erreichbar aber kein Weiterweg
					pChildNode->m_eFAStarListType = FASTARLIST_CLOSED;
				}
			}
			else
			{
				pChildNode->m_bOnStack = false;
				pChildNode = NULL;
			}
		}
		else if (!pathValid_join(pParentNode, pChildNode, m_kSettings.pGroup, m_kSettings.iFlags))
		{
			pChildNode = NULL;
		}

		if (pChildNode == NULL)
		{
			continue;
		}

		if (iX == m_kSettings.iDestX && iY == m_kSettings.iDestY)
		{
			m_pEndNode = pChildNode;
		}

		if (pParentNode->m_iKnownCost < pChildNode->m_iKnownCost)
		{
			int iNewCost = pParentNode->m_iKnownCost + pathCost(pParentNode, pChildNode, 666, &m_kSettings, NULL);
			FAssert(iNewCost > 0);

			if (iNewCost < pChildNode->m_iKnownCost)
			{
				int iCostDelta = iNewCost - pChildNode->m_iKnownCost;

				pChildNode->m_iKnownCost = iNewCost;
				pChildNode->m_iTotalCost = pChildNode->m_iKnownCost + pChildNode->m_iHeuristicCost;

				// 7.19.2 Kind beim alten Elternknoten austragen
				if (pChildNode->m_pParent != NULL)
				{
					FAStarNode* pOldParent = pChildNode->m_pParent;
					for (int iJ = 0; iJ < pOldParent->m_iNumChildren; iJ++)
					{
						if (pOldParent->m_apChildren[iJ] == pChildNode)
						{
							for (iJ++; iJ < pOldParent->m_iNumChildren; iJ++)
							{
								pOldParent->m_apChildren[iJ - 1] = pOldParent->m_apChildren[iJ];
							}
							pOldParent->m_apChildren[iJ - 1] = NULL;
							pOldParent->m_iNumChildren--;
						}
					}
					pathAdd(pParentNode, pChildNode, ASNC_PARENTADD_UP, &m_kSettings, NULL);
				}

				FAssert(pParentNode->m_iNumChildren < NUM_DIRECTION_TYPES);
				pParentNode->m_apChildren[pParentNode->m_iNumChildren] = pChildNode;
				pParentNode->m_iNumChildren++;
				pChildNode->m_pParent = pParentNode;

				if (pChildNode->m_eFAStarListType == FASTARLIST_OPEN)
				{
					PushOpen(pChildNode);
				}

				ForwardPropagate(pChildNode, iCostDelta);
			}
		}
	}

	return true;
}

// 7.19.2 neue Kosten an alle Nachfolger weitergeben
void KmodPathFinder::ForwardPropagate(FAStarNode* pHead, int iCostDelta)
{
	for (int iI = 0; iI < pHead->m_iNumChildren; iI++)
	{
		FAStarNode* pChild = pHead->m_apChildren[iI];
		FAssert(pChild->m_pParent == pHead);

		int iOldMoves = pChild->m_iData1;
		int iOldTurns = pChild->m_iData2;
		pathAdd(pHead, pChild, ASNC_PARENTADD_UP, &m_kSettings, NULL);

		int iNewDelta = pHead->m_iKnownCost + pathCost(pHead, pChild, 666, &m_kSettings, NULL) - pChild->m_iKnownCost;

		pChild->m_iKnownCost += iNewDelta;
		pChild->m_iTotalCost += iNewDelta;

		if (iNewDelta != 0 && pChild->m_eFAStarListType == FASTARLIST_OPEN)
		{
			PushOpen(pChild);
		}

		if (iNewDelta != 0 || iOldMoves != pChild->m_iData1 || iOldTurns != pChild->m_iData2)
		{
			ForwardPropagate(pChild, iNewDelta);
		}
	}
}
