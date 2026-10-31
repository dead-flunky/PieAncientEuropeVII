#pragma once

// 7.19.2 Wegsuche nach K-Mod 1.46, Knoten bleiben zwischen Aufrufen erhalten
// 7.19.2 Reset nur ueber Generationszaehler, offene Liste als Heap

#ifndef KMOD_PATHFINDER_H
#define KMOD_PATHFINDER_H

// 7.19.2 Schalter 1 = neue Wegsuche, 0 = alte Wegsuche der EXE zum Vergleich
#define PAE_KMOD_PATHFINDER 1

#include <vector>
#include "FAStarNode.h"

class CvSelectionGroup;

struct CvPathSettings
{
	CvPathSettings();

	CvSelectionGroup* pGroup;
	int iFlags;
	int iHeuristicWeight;
	int iDestX;
	int iDestY;
};

class KmodPathFinder
{
public:
	static void InitHeuristicWeights();
	static int MinimumStepCost(int iBaseMoves);

	KmodPathFinder();
	~KmodPathFinder();

	void SetSettings(const CvSelectionGroup* pGroup, int iFlags);
	bool GeneratePath(int iX1, int iY1, int iX2, int iY2);
	FAStarNode* GetEndNode() const { return m_pEndNode; }
	void Reset();

protected:
	struct OpenEntry
	{
		int iCost;
		FAStarNode* pNode;
	};
	struct OpenEntryGreater
	{
		bool operator()(const OpenEntry& a, const OpenEntry& b) const { return a.iCost > b.iCost; }
	};

	bool ValidateNodeMap();
	FAStarNode& GetNode(int iX, int iY);
	bool IsAttackDest(int iX, int iY) const;
	void AddStartNode();
	void PushOpen(FAStarNode* pNode);
	void RebuildOpenList(bool bRecalcHeuristics);
	bool ProcessNode();
	void ForwardPropagate(FAStarNode* pHead, int iCostDelta);

	FAStarNode* m_pNodeData;
	int* m_piGeneration;
	int m_iGeneration;
	std::vector<OpenEntry> m_aOpenList;

	CvPathSettings m_kSettings;
	int m_iGroupID;
	int m_iGroupOwner;
	int m_iGroupUnits;
	int m_iStartX;
	int m_iStartY;
	bool m_bDestAttack;
	FAStarNode* m_pEndNode;
	int m_iMapWidth;
	int m_iMapHeight;

	static int s_iAdmissibleBaseWeight;
	static int s_iAdmissibleScaledWeight;
};

#endif
