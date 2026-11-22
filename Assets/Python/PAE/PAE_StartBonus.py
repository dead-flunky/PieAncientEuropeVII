# Startausgleich fuer Zufallskarten (PAE 7.22)
# Jeder Startpunkt bekommt:
# - Kupfer im Stadtradius
# - Zinn oder Blei in 3 bis 5 Feldern Abstand
# - Eisen in 4 bis 6 Feldern Abstand
# - mindestens eine Nahrungsressource im Stadtradius (Esel, Pferd, Kamel zaehlen nicht)
# Metalle duerfen laut XML nur auf Huegeln liegen. Fehlt ein passender Huegel, wird ein flaches Feld zum Huegel.
# Aufruf einmal in CvEventManager.onGameStart, nur ohne Szenario.

# Imports
from CvPythonExtensions import (CyGlobalContext, CyMap, PlotTypes,
											YieldTypes, plotXY, stepDistance)
import CvUtil

# Defines
gc = CyGlobalContext()

# Abstaende (Felder) je Ressource: (min, max)
COPPER_RANGE = (1, 2)
TIN_RANGE = (3, 5)
IRON_RANGE = (4, 6)

# Abstand zu fremden Startpunkten, unter dem nichts gesetzt wird
MIN_DIST_OTHER_START = 3

# Zaehlen nicht als Nahrung
lNoFood = ["BONUS_ESEL", "BONUS_HORSE", "BONUS_CAMEL"]
# Moegliche Nahrung an Land und im Wasser, Reihenfolge ohne Bedeutung
lFoodLand = ["BONUS_COW", "BONUS_PIG", "BONUS_SHEEP", "BONUS_DEER", "BONUS_WHEAT", "BONUS_GERSTE"]
lFoodWater = ["BONUS_FISH"]

# Gelaende, das fuer Metalle zum Huegel werden darf
lHillTerrains = ["TERRAIN_GRASS", "TERRAIN_PLAINS", "TERRAIN_TUNDRA", "TERRAIN_DESERT"]
lHillFeatures = ["FEATURE_FOREST", "FEATURE_DICHTERWALD", "FEATURE_SAVANNA"]


def isScenario():
		sMap = CyMap().getMapScriptName()
		if sMap.lower().find("wbsave") != -1:
				return True
		# PAE-Szenarien tragen ihren Namen im Feld 0,0
		if CvUtil.getScriptData(CyMap().plot(0, 0), ["S", "t"]) != "":
				return True
		return False


def isFatCross(dx, dy):
		return abs(dx) <= 2 and abs(dy) <= 2 and not (abs(dx) == 2 and abs(dy) == 2)


def getStarts():
		lStarts = []
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				pPlayer = gc.getPlayer(iPlayer)
				if pPlayer.isAlive():
						pPlot = pPlayer.getStartingPlot()
						if pPlot is not None and not pPlot.isNone():
								lStarts.append((iPlayer, pPlot))
		return lStarts


def getRingPlots(pStart, iMin, iMax, bFatCross):
		lPlots = []
		for dx in range(-iMax, iMax + 1):
				for dy in range(-iMax, iMax + 1):
						iDist = max(abs(dx), abs(dy))
						if iDist < iMin:
								continue
						if bFatCross and not isFatCross(dx, dy):
								continue
						pPlot = plotXY(pStart.getX(), pStart.getY(), dx, dy)
						if pPlot is None or pPlot.isNone():
								continue
						lPlots.append(pPlot)
		return lPlots


def shuffle(lList):
		# Fisher-Yates mit Spiel-Zufall (MP-sicher)
		for i in range(len(lList) - 1, 0, -1):
				j = gc.getGame().getSorenRandNum(i + 1, "PAE_StartBonus shuffle")
				lList[i], lList[j] = lList[j], lList[i]
		return lList


def isFreePlot(pPlot, iPlayer, lStarts):
		if pPlot.isStartingPlot() or pPlot.isCity():
				return False
		if pPlot.getBonusType(-1) != -1:
				return False
		if pPlot.getImprovementType() != -1:
				return False
		if pPlot.isOwned() and pPlot.getOwner() != iPlayer:
				return False
		for (iOther, pOther) in lStarts:
				if iOther != iPlayer:
						if stepDistance(pPlot.getX(), pPlot.getY(), pOther.getX(), pOther.getY()) < MIN_DIST_OTHER_START:
								return False
		return True


def hasBonusNear(pStart, lBonus, iMax, bFatCross):
		for pPlot in getRingPlots(pStart, 0, iMax, bFatCross):
				if pPlot.getBonusType(-1) in lBonus:
						return True
		return False


def canBecomeHill(pPlot, pStart):
		if pPlot.isWater() or pPlot.isPeak() or pPlot.isHills():
				return False
		if pPlot.getArea() != pStart.getArea():
				return False
		if pPlot.getTerrainType() not in [gc.getInfoTypeForString(x) for x in lHillTerrains]:
				return False
		iFeature = pPlot.getFeatureType()
		if iFeature != -1 and iFeature not in [gc.getInfoTypeForString(x) for x in lHillFeatures]:
				return False
		return True


def placeBonus(iPlayer, pStart, lStarts, lBonus, iMin, iMax, bFatCross, bMakeHill):
		# 1. Durchgang: Feld, auf das die Ressource schon passt
		# 2. Durchgang: flaches Feld wird zum Huegel (nur Metalle)
		lPlots = shuffle(getRingPlots(pStart, iMin, iMax, bFatCross))
		for eBonus in lBonus:
				for pPlot in lPlots:
						if pPlot.getArea() != pStart.getArea() and not pPlot.isWater():
								continue
						if isFreePlot(pPlot, iPlayer, lStarts) and pPlot.canHaveBonus(eBonus, False):
								pPlot.setBonusType(eBonus)
								return pPlot
		if bMakeHill:
				for eBonus in lBonus:
						for pPlot in lPlots:
								if isFreePlot(pPlot, iPlayer, lStarts) and canBecomeHill(pPlot, pStart):
										pPlot.setPlotType(PlotTypes.PLOT_HILLS, True, True)
										if pPlot.canHaveBonus(eBonus, False):
												pPlot.setBonusType(eBonus)
												return pPlot
										# passt trotzdem nicht: zurueck auf flach
										pPlot.setPlotType(PlotTypes.PLOT_LAND, True, True)
		return None


def hasFood(pStart):
		lNo = [gc.getInfoTypeForString(x) for x in lNoFood]
		for pPlot in getRingPlots(pStart, 1, 2, True):
				eBonus = pPlot.getBonusType(-1)
				if eBonus != -1 and eBonus not in lNo:
						if gc.getBonusInfo(eBonus).getYieldChange(YieldTypes.YIELD_FOOD) > 0:
								return True
		return False


def getFoodBonusList(iPlayer):
		# zuerst Nahrung, die der Spieler schon sieht
		pTeam = gc.getTeam(gc.getPlayer(iPlayer).getTeam())
		lKnown = []
		lHidden = []
		for s in lFoodLand + lFoodWater:
				eBonus = gc.getInfoTypeForString(s)
				if eBonus == -1:
						continue
				iTech = gc.getBonusInfo(eBonus).getTechReveal()
				if iTech == -1 or pTeam.isHasTech(iTech):
						lKnown.append(eBonus)
				else:
						lHidden.append(eBonus)
		return shuffle(lKnown) + shuffle(lHidden)


def doStartBonus():
		if isScenario():
				return

		eCopper = gc.getInfoTypeForString("BONUS_COPPER")
		eTin = gc.getInfoTypeForString("BONUS_ZINN")
		eLead = gc.getInfoTypeForString("BONUS_COAL")
		eIron = gc.getInfoTypeForString("BONUS_IRON")

		lStarts = getStarts()
		for (iPlayer, pStart) in lStarts:
				sName = "%d %s" % (iPlayer, gc.getCivilizationInfo(gc.getPlayer(iPlayer).getCivilizationType()).getType())

				# Kupfer im Stadtradius
				if not hasBonusNear(pStart, [eCopper], 2, True):
						pPlot = placeBonus(iPlayer, pStart, lStarts, [eCopper], COPPER_RANGE[0], COPPER_RANGE[1], True, True)
						printResult(sName, "Kupfer", pPlot)

				# Zinn oder Blei
				if not hasBonusNear(pStart, [eTin, eLead], TIN_RANGE[1], False):
						lBonus = [eTin, eLead]
						if gc.getGame().getSorenRandNum(2, "PAE_StartBonus tin or lead") == 1:
								lBonus = [eLead, eTin]
						pPlot = placeBonus(iPlayer, pStart, lStarts, lBonus, TIN_RANGE[0], TIN_RANGE[1], False, True)
						printResult(sName, "Zinn/Blei", pPlot)

				# Eisen
				if not hasBonusNear(pStart, [eIron], IRON_RANGE[1], False):
						pPlot = placeBonus(iPlayer, pStart, lStarts, [eIron], IRON_RANGE[0], IRON_RANGE[1], False, True)
						printResult(sName, "Eisen", pPlot)

				# Nahrung im Stadtradius
				if not hasFood(pStart):
						pPlot = placeBonus(iPlayer, pStart, lStarts, getFoodBonusList(iPlayer), 1, 2, True, False)
						printResult(sName, "Nahrung", pPlot)


def printResult(sName, sWhat, pPlot):
		if pPlot is None:
				print "PAE_StartBonus: %s %s kein Platz gefunden" % (sName, sWhat)
		else:
				print "PAE_StartBonus: %s %s %s auf %d,%d" % (sName, sWhat, gc.getBonusInfo(pPlot.getBonusType(-1)).getType(), pPlot.getX(), pPlot.getY())
