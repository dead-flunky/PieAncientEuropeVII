# Sid Meier's Civilization 4
# Copyright Firaxis Games 2005
#
# CvRandomEventInterface.py
#
# These functions are App Entry Points from C++
# WARNING: These function names should not be changed
# WARNING: These functions can not be placed into a class
#
# No other modules should import this
#
# all ancient BTS events
# all PAE events of PAE VI made by Thorgal
# the new ones by the civ community and me
from CvPythonExtensions import (CyGlobalContext, CyTranslator, UnitAITypes,
											DirectionTypes, GameOptionTypes, CyMap,
											CyCamera, BuildingTypes, CyInterface,
											InterfaceMessageTypes, CommerceTypes,
											ReligionTypes, CyPopupInfo, ButtonPopupTypes,
											WarPlanTypes, DomainTypes, plotDistance,ColorTypes,
											MemoryTypes, plotXY, isLimitedWonderClass, OrderTypes)
import CvUtil
import PAE_City
import PAE_Lists as L

gc = CyGlobalContext()
localText = CyTranslator()

# Pie: important fact:
# EventTriggerInfos.xml: kTriggeredData = argsList[0]
# EventInfos.xml: kTriggeredData = argsList[1]

######## HOLY MOUNTAIN ###########

def getHelpHolyMountain1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		szHelp = ""

		map = gc.getMap()
		iMinPoints = gc.getWorldInfo(map.getWorldSize()).getDefaultPlayers() / 2

		iReligion = gc.getPlayer(kTriggeredData.ePlayer).getStateReligion()

		if iReligion != -1:
				Temples = getTemples()
				for iTemple in Temples:
						if gc.getBuildingInfo(iTemple).getReligionType() == iReligion:
								szHelp = localText.getText("TXT_KEY_EVENT_HOLY_MOUNTAIN_HELP", (gc.getBuildingInfo(iTemple).getTextKey(), gc.getBuildingInfo(iTemple).getTextKey(), iMinPoints))
								break

		return szHelp

def canTriggerHolyMountain(argsList):
		kTriggeredData = argsList[0]
		# map = gc.getMap()

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if plot.getOwner() == -1:
				return True

		return False

def expireHolyMountain1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if plot is None:
				return True

		if plot.getOwner() != kTriggeredData.ePlayer and plot.getOwner() != -1:
				# for PAE and the black fog of war
				CvUtil.removeScriptData(plot, "H")
				return True

		return False

def canTriggerHolyMountainDone(argsList):

		kTriggeredData = argsList[0]
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		if kOrigTriggeredData is None:
				return False

		plot = gc.getMap().plot(kOrigTriggeredData.iPlotX, kOrigTriggeredData.iPlotY)
		if plot is None:
				return False

		if plot.getOwner() != kTriggeredData.ePlayer:
				return False

		# for PAE and the black fog of war
		CvUtil.removeScriptData(plot, "H")

		return True

def canTriggerHolyMountainRevealed(argsList):

		kTriggeredData = argsList[0]
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		if kOrigTriggeredData is None:
				return False

		iNumPoints = 0

		Temples = getTemples()
		for iTemple in Temples:
				if gc.getBuildingInfo(iTemple).getReligionType() == kOrigTriggeredData.eReligion:
						iNumPoints += player.countNumBuildings(iTemple)

		if player.countNumBuildings(gc.getInfoTypeForString("BUILDING_ORACLE2")) > 0:
				iNumPoints = iNumPoints * 2
		if player.countNumBuildings(gc.getInfoTypeForString("BUILDING_ORACLE")) > 0:
				iNumPoints = iNumPoints * 2

		if iNumPoints < gc.getWorldInfo(gc.getMap().getWorldSize()).getDefaultPlayers() / 2:
				return False

		plot = gc.getMap().plot(kOrigTriggeredData.iPlotX, kOrigTriggeredData.iPlotY)
		if plot is None:
				return False

		plot.setRevealed(player.getTeam(), True, True, -1)
		# for PAE and the black fog of war
		CvUtil.addScriptData(plot, "H", "X")

		if kTriggeredData.ePlayer == gc.getGame().getActivePlayer():
				CyCamera().JustLookAtPlot(CyMap().plot(kOrigTriggeredData.iPlotX, kOrigTriggeredData.iPlotY))

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iPlotX = kOrigTriggeredData.iPlotX
		kActualTriggeredDataObject.iPlotY = kOrigTriggeredData.iPlotY

		return True

def doHolyMountainRevealed(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		if kTriggeredData.ePlayer == gc.getGame().getActivePlayer():
				CyCamera().JustLookAtPlot(CyMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY))

		return 1

def getTemples():
		Temples = [
			gc.getInfoTypeForString("BUILDING_ZORO_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_PHOEN_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_SUMER_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_ROME_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_GREEK_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_CELTIC_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_EGYPT_TEMPLE"),
			gc.getInfoTypeForString("BUILDING_NORDIC_TEMPLE")
		]
		return Temples


######## PESTILENCE (Termiten, Heuschrecken) ###########

# PAE 7.19.1: Ressource geht erst ab Klassik verloren
def getHelpPestilence1(argsList):
		kTriggeredData = argsList[1]
		szHelp = ""
		if gc.getPlayer(kTriggeredData.ePlayer).getCurrentEra() >= gc.getInfoTypeForString("ERA_CLASSICAL"):
			iBonus = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY).getBonusType(-1)
			if iBonus != -1:
				szHelp = localText.getText("TXT_KEY_EVENT_BONUS_REMOVE", (gc.getBonusInfo(iBonus).getTextKey(), ))
		return szHelp

def applyPestilence1(argsList):
		kTriggeredData = argsList[1]
		if gc.getPlayer(kTriggeredData.ePlayer).getCurrentEra() >= gc.getInfoTypeForString("ERA_CLASSICAL"):
			gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY).setBonusType(-1)


######## MARATHON ###########

def canTriggerMarathon(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		team = gc.getTeam(player.getTeam())

		if team.AI_getAtWarCounter(otherPlayer.getTeam()) == 1:
				(loopUnit, iter) = otherPlayer.firstUnit(False)
				while loopUnit:
						plot = loopUnit.plot()
						if not plot.isNone():
								if plot.getOwner() == kTriggeredData.ePlayer:
										return True
						(loopUnit, iter) = otherPlayer.nextUnit(iter, False)

		return False

######## WEDDING FEUD ###########


def doWeddingFeud2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				if loopCity.isHasReligion(kTriggeredData.eReligion):
						loopCity.changeHappinessTimer(30)
				(loopCity, iter) = player.nextCity(iter, False)

		return 1


def getHelpWeddingFeud2(argsList):
		# iEvent = argsList[0]
		# event = gc.getEventInfo(iEvent)
		kTriggeredData = argsList[1]
		religion = gc.getReligionInfo(kTriggeredData.eReligion)

		szHelp = localText.getText("TXT_KEY_EVENT_WEDDING_FEUD_2_HELP", (gc.getDefineINT("TEMP_HAPPY"), 30, religion.getChar()))

		return szHelp


def canDoWeddingFeud3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getGold() - 10 * player.getNumCities() < 0:
				return False

		return True


def doWeddingFeud3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		for iLoopPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iLoopPlayer)
				if loopPlayer.isAlive() and loopPlayer.getStateReligion() == player.getStateReligion():
						loopPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 1)
						player.AI_changeAttitudeExtra(iLoopPlayer, 1)

		if gc.getTeam(destPlayer.getTeam()).canDeclareWar(player.getTeam()):
				if destPlayer.isHuman():
						# this works only because it's a single-player only event
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
						popupInfo.setText(localText.getText("TXT_KEY_EVENT_WEDDING_FEUD_OTHER_3", (gc.getReligionInfo(kTriggeredData.eReligion).getAdjectiveKey(), player.getCivilizationShortDescriptionKey())))
						popupInfo.setData1(kTriggeredData.eOtherPlayer)
						popupInfo.setData2(kTriggeredData.ePlayer)
						popupInfo.setPythonModule("CvRandomEventInterface")
						popupInfo.setOnClickedPythonCallback("weddingFeud3Callback")
						popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_YES", ()), "")
						popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_NO", ()), "")
						popupInfo.addPopup(kTriggeredData.eOtherPlayer)
				else:
						gc.getTeam(destPlayer.getTeam()).declareWar(player.getTeam(), False, WarPlanTypes.WARPLAN_LIMITED)

		return 1


def weddingFeud3Callback(argsList):
		iButton = argsList[0]
		iData1 = argsList[1]
		iData2 = argsList[2]
		# iData3 = argsList[3]
		# szText = argsList[4]
		# bOption1 = argsList[5]
		# bOption2 = argsList[6]

		if iButton == 0:
				destPlayer = gc.getPlayer(iData1)
				player = gc.getPlayer(iData2)
				gc.getTeam(destPlayer.getTeam()).declareWar(player.getTeam(), False, WarPlanTypes.WARPLAN_LIMITED)

		return 0


def getHelpWeddingFeud3(argsList):
		# iEvent = argsList[0]
		# event = gc.getEventInfo(iEvent)
		kTriggeredData = argsList[1]
		religion = gc.getReligionInfo(kTriggeredData.eReligion)

		szHelp = localText.getText("TXT_KEY_EVENT_WEDDING_FEUD_3_HELP", (1, religion.getChar()))

		return szHelp

######## SPICY ###########


def canTriggerSpicy(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSpice = gc.getInfoTypeForString("BONUS_SPICES")
		iHappyBonuses = 0
		# bSpices = False
		for i in range(gc.getNumBonusInfos()):
				bonus = gc.getBonusInfo(i)
				iNum = player.getNumAvailableBonuses(i)
				if iNum > 0:
						if bonus.getHappiness() > 0:
								iHappyBonuses += 1
								if iHappyBonuses > 4:
										return False
						if i == iSpice:
								return False

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if not plot.canHaveBonus(iSpice, False):
				return False

		return True


def doSpicy2(argsList):
		#  need this because plantations are notmally not allowed unless there are already spices
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		if not plot.isNone():
				plot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_PLANTATION"))

		return 1


def getHelpSpicy2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iPlantation = gc.getInfoTypeForString("IMPROVEMENT_PLANTATION")
		szHelp = localText.getText("TXT_KEY_EVENT_IMPROVEMENT_GROWTH", (gc.getImprovementInfo(iPlantation).getTextKey(), ))

		return szHelp

######## BABY BOOM ###########


def canTriggerBabyBoom(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())

		if team.getAtWarCount(True) > 0:
				return False

		for iLoopTeam in range(gc.getMAX_CIV_TEAMS()):
				if iLoopTeam != player.getTeam():
						if team.AI_getAtPeaceCounter(iLoopTeam) == 1:
								return True

		return False


######## LOOTERS ###########

def getHelpLooters3(argsList):
	iEvent = argsList[0]
	kTriggeredData = argsList[1]
	otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
	city = otherPlayer.getCity(kTriggeredData.iOtherPlayerCityId)
	szHelp = localText.getText("TXT_KEY_EVENT_LOOTERS_3_HELP", (1, 2, city.getNameKey()))
	return szHelp

def canApplyLooters3(argsList):
	iEvent = argsList[0]
	kTriggeredData = argsList[1]
	otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
	city = otherPlayer.getCity(kTriggeredData.iOtherPlayerCityId)
	iNumBuildings = 0
	for iBuilding in range(gc.getNumBuildingInfos()):
		if iBuilding in L.LDoNotDestroy:
			continue
		if (city.getNumRealBuilding(iBuilding) > 0 and gc.getBuildingInfo(iBuilding).getProductionCost() <= 100 and gc.getBuildingInfo(iBuilding).getProductionCost() > 0  and not isLimitedWonderClass(gc.getBuildingInfo(iBuilding).getBuildingClassType())):
			iNumBuildings += 1
	return (iNumBuildings > 0)

def applyLooters3(argsList):
	iEvent = argsList[0]
	kTriggeredData = argsList[1]
	otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
	city = otherPlayer.getCity(kTriggeredData.iOtherPlayerCityId)
	iNumBuildings = gc.getGame().getSorenRandNum(2, "Looters event number of buildings destroyed")
	iNumBuildingsDestroyed = 0
	listBuildings = []
	for iBuilding in range(gc.getNumBuildingInfos()):
		# PAE 7.19.2: passive Spielgebaeude nie zerstoeren
		if iBuilding in L.LDoNotDestroy:
			continue
		if (city.getNumRealBuilding(iBuilding) > 0 and gc.getBuildingInfo(iBuilding).getProductionCost() <= 100 and gc.getBuildingInfo(iBuilding).getProductionCost() > 0  and not isLimitedWonderClass(gc.getBuildingInfo(iBuilding).getBuildingClassType())):
			listBuildings.append(iBuilding)
	for i in range(iNumBuildings+1):
		if len(listBuildings) > 0:
			iBuilding = listBuildings[gc.getGame().getSorenRandNum(len(listBuildings), "Looters event building destroyed")]
			szBuffer = localText.getText("TXT_KEY_EVENT_CITY_BUILDING_DESTROYED", (gc.getBuildingInfo(iBuilding).getTextKey(), ))
			CyInterface().addMessage(kTriggeredData.eOtherPlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_BOMBARDED", InterfaceMessageTypes.MESSAGE_TYPE_INFO, gc.getBuildingInfo(iBuilding).getButton(), gc.getInfoTypeForString("COLOR_RED"), city.getX(), city.getY(), True, True)
			city.setNumRealBuilding(iBuilding, 0)
			iNumBuildingsDestroyed += 1
			listBuildings.remove(iBuilding)
	if iNumBuildingsDestroyed > 0:
		szBuffer = localText.getText("TXT_KEY_EVENT_NUM_BUILDINGS_DESTROYED", (iNumBuildingsDestroyed, gc.getPlayer(kTriggeredData.eOtherPlayer).getCivilizationAdjectiveKey(), city.getNameKey()))
		CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_BOMBARDED", InterfaceMessageTypes.MESSAGE_TYPE_INFO, None, gc.getInfoTypeForString("COLOR_WHITE"), -1, -1, True, True)


######## BROTHERS IN NEED ###########

def canTriggerBrothersInNeed(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)
		otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		if not player.canTradeNetworkWith(kTriggeredData.eOtherPlayer):
				return False

		listResources = []
		listResources.append(gc.getInfoTypeForString("BONUS_COPPER"))
		listResources.append(gc.getInfoTypeForString("BONUS_IRON"))
		listResources.append(gc.getInfoTypeForString("BONUS_HORSE"))
		listResources.append(gc.getInfoTypeForString("BONUS_IVORY"))
		listResources.append(gc.getInfoTypeForString("BONUS_ZINN"))
		listResources.append(gc.getInfoTypeForString("BONUS_BRONZE"))

		bFound = False
		for iResource in listResources:
				if player.getNumTradeableBonuses(iResource) > 1 and otherPlayer.getNumAvailableBonuses(iResource) <= 0:
						bFound = True
						break

		if not bFound:
				return False

		for iTeam in range(gc.getMAX_CIV_TEAMS()):
				if iTeam != player.getTeam() and iTeam != otherPlayer.getTeam() and gc.getTeam(iTeam).isAlive():
						if gc.getTeam(iTeam).isAtWar(otherPlayer.getTeam()) and not gc.getTeam(iTeam).isAtWar(player.getTeam()):
								return True

		return False


def canDoBrothersInNeed1(argsList):
		kTriggeredData = argsList[1]
		newArgs = (kTriggeredData, )

		return canTriggerBrothersInNeed(newArgs)

####### City Fire / Stadtbrand ######
# auch in PAE_City doStadtbrand definiert
# und in CvMainInterface bei Brandgefahr/Stadtbrand
# City-Status (Pop): 3, 6, 12, 20
def canTriggerCityFire(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
			return False

		if city.plot().getLatitude() <= 0:
			return False

		iCityPop = city.getPopulation()
		iChance = 0
		# Feuerwehr: immer 90% Schutz
		if city.isHasBuilding(gc.getInfoTypeForString("BUILDING_FEUERWEHR")):
			iChance = 9
		# Aquaedukt: immer 80% Schutz
		elif city.isHasBuilding(gc.getInfoTypeForString("BUILDING_AQUEDUCT")):
			iChance = 8
		# Bewässerung: 50% Schutz
		#elif (
		#	city.isHasBuilding(gc.getInfoTypeForString("BUILDING_LEVEE")) or
		#	city.isHasBuilding(gc.getInfoTypeForString("BUILDING_QANAT")) or
		#	city.isHasBuilding(gc.getInfoTypeForString("BUILDING_LEVEE2"))
		#	):
		#	iChance = 5
		# Zisterne: 50% Schutz +/- 10% je nach Pop
		elif city.isHasBuilding(gc.getInfoTypeForString("BUILDING_ZISTERNE")):
			iChance += 11 - iCityPop
		# Brunnen: 50% Schutz +/- 10% je nach Pop
		elif city.isHasBuilding(gc.getInfoTypeForString("BUILDING_BRUNNEN")):
			iChance += 8 - iCityPop

		if iChance < gc.getGame().getSorenRandNum(10, "City Fire in RandomEventInterface") + 1:
			return True

		return False

####### City Fire Crisis ######

def canApplyCityFire1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# Chance 1:2: Brand unter Kontrolle
		return (gc.getGame().getGameTurn() * kTriggeredData.iCityId) % 2 == 0

def canApplyCityFire2(argsList):
		return not canApplyCityFire1(argsList)

# PAE 7.17: City Fire
def setCityFire(argsList):
		kTriggeredData = argsList[0]
		ePlayer = kTriggeredData.ePlayer
		iCity = kTriggeredData.iCityId
		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)
		city.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_FIRE"), 1)

######## HURRICANE ###########
######## PAE changes #########

def canTriggerHurricaneCity(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
			return False

		if not city.isCoastal(gc.getMIN_WATER_SIZE_FOR_OCEAN()):
			return False

		if city.plot().getLatitude() <= 0:
			return False

		if city.getPopulation() < 6:
			return False

		return True

# PAE: Der Sturm trifft ein festes Gebaeude (ohne Zufall: Popup und Ausfuehrung zeigen dasselbe, MP bleibt synchron)
def getHurricaneBuilding(kTriggeredData):
		city = gc.getPlayer(kTriggeredData.ePlayer).getCity(kTriggeredData.iCityId)
		listBuildings = []
		for iBuilding in range(gc.getNumBuildingInfos()):
			# PAE 7.19.2: passive Spielgebaeude nie zerstoeren
			if iBuilding in L.LDoNotDestroy:
				continue
			if city.getNumRealBuilding(iBuilding) > 0 and gc.getBuildingInfo(iBuilding).getProductionCost() > 0 and not isLimitedWonderClass(gc.getBuildingInfo(iBuilding).getBuildingClassType()):
				listBuildings.append(iBuilding)
		if not listBuildings:
			return -1
		return listBuildings[(kTriggeredData.iTurn + kTriggeredData.iCityId) % len(listBuildings)]

def getHurricaneCost(kTriggeredData):
		iBuilding = getHurricaneBuilding(kTriggeredData)
		if iBuilding == -1:
			return 0
		return gc.getPlayer(kTriggeredData.ePlayer).getBuildingProductionNeeded(iBuilding) * 2

def getHelpHurricane1(argsList):
		kTriggeredData = argsList[1]
		iBuilding = getHurricaneBuilding(kTriggeredData)
		if iBuilding == -1:
			return ""
		return localText.getText("TXT_KEY_EVENT_HURRICANE_1_HELP", (gc.getBuildingInfo(iBuilding).getTextKey(), ))

def getHelpHurricane2(argsList):
		kTriggeredData = argsList[1]
		iBuilding = getHurricaneBuilding(kTriggeredData)
		if iBuilding == -1:
			return ""
		return localText.getText("TXT_KEY_EVENT_HURRICANE_2_HELP", (gc.getBuildingInfo(iBuilding).getTextKey(), getHurricaneCost(kTriggeredData)))

def canApplyHurricane2(argsList):
		kTriggeredData = argsList[1]
		if getHurricaneBuilding(kTriggeredData) == -1:
			return False
		return gc.getPlayer(kTriggeredData.ePlayer).getGold() >= getHurricaneCost(kTriggeredData)

def applyHurricane1(argsList):
		kTriggeredData = argsList[1]
		city = gc.getPlayer(kTriggeredData.ePlayer).getCity(kTriggeredData.iCityId)
		iBuilding = getHurricaneBuilding(kTriggeredData)
		if iBuilding != -1:
			szBuffer = localText.getText("TXT_KEY_EVENT_CITY_BUILDING_DESTROYED", (gc.getBuildingInfo(iBuilding).getTextKey(), ))
			CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_BOMBARDED", InterfaceMessageTypes.MESSAGE_TYPE_INFO,
							gc.getBuildingInfo(iBuilding).getButton(), gc.getInfoTypeForString("COLOR_RED"), city.getX(), city.getY(), True, True)
			city.setNumRealBuilding(iBuilding, 0)
			# PAE 7.17:
			city.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CITY_RUINS"), 1)
		PAE_City.doCheckCityState(city)

def applyHurricane2(argsList):
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		player.changeGold(-getHurricaneCost(kTriggeredData))
		PAE_City.doCheckCityState(player.getCity(kTriggeredData.iCityId))


def applyCityFire(argsList):
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)

		listCheapBuildings = []
		listExpensiveBuildings = []
		for iBuilding in range(gc.getNumBuildingInfos()):
			# PAE 7.19.2: passive Spielgebaeude nie zerstoeren
			if iBuilding in L.LDoNotDestroy:
				continue
			pBuildingInfo = gc.getBuildingInfo(iBuilding)
			if city.getNumRealBuilding(iBuilding) > 0 and pBuildingInfo.getProductionCost() > 0:
				if not isLimitedWonderClass(pBuildingInfo.getBuildingClassType()):
					if pBuildingInfo.getProductionCost() <= 100:
						listCheapBuildings.append(iBuilding)
					else:
						listExpensiveBuildings.append(iBuilding)

		iRand = 0
		if city.getPopulation() >= 12 and listExpensiveBuildings:
			iRand = gc.getGame().getSorenRandNum(2, "City Fire event type of building destroyed")

		if iRand == 0 and len(listCheapBuildings) > 0:
				iBuilding = listCheapBuildings[gc.getGame().getSorenRandNum(len(listCheapBuildings), "Hurricane event cheap building destroyed")]
				if city.isHasBuilding(iBuilding):
					szBuffer = localText.getText("TXT_KEY_EVENT_CITY_BUILDING_DESTROYED", (gc.getBuildingInfo(iBuilding).getTextKey(), ))
					CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_BOMBARDED", InterfaceMessageTypes.MESSAGE_TYPE_INFO,
									gc.getBuildingInfo(iBuilding).getButton(), gc.getInfoTypeForString("COLOR_RED"), city.getX(), city.getY(), True, True)
					city.setNumRealBuilding(iBuilding, 0)
		elif len(listExpensiveBuildings) > 0:
				iBuilding = listExpensiveBuildings[gc.getGame().getSorenRandNum(len(listExpensiveBuildings), "Hurricane event expensive building destroyed")]
				if city.isHasBuilding(iBuilding):
					szBuffer = localText.getText("TXT_KEY_EVENT_CITY_BUILDING_DESTROYED", (gc.getBuildingInfo(iBuilding).getTextKey(), ))
					CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_BOMBARDED", InterfaceMessageTypes.MESSAGE_TYPE_INFO,
									gc.getBuildingInfo(iBuilding).getButton(), gc.getInfoTypeForString("COLOR_RED"), city.getX(), city.getY(), True, True)
					city.setNumRealBuilding(iBuilding, 0)

		# PAE 7.17:
		city.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CITY_RUINS"), 1)

######## CYCLONE ###########

def canTriggerCycloneCity(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
				return False

		if not city.isCoastal(gc.getMIN_WATER_SIZE_FOR_OCEAN()):
				return False

		if city.plot().getLatitude() >= 0:
				return False

		return True

######## MONSOON ###########


def canTriggerMonsoonCity(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
				return False

		if city.isCoastal(gc.getMIN_WATER_SIZE_FOR_OCEAN()):
				return False

		iJungleType = gc.getInfoTypeForString('FEATURE_JUNGLE')

		for iDX in range(-3, 4):
				for iDY in range(-3, 4):
						pLoopPlot = plotXY(city.getX(), city.getY(), iDX, iDY)
						if not pLoopPlot.isNone() and pLoopPlot.getFeatureType() == iJungleType:
								return True

		return False

######## CHAMPION ###########


def canTriggerChampion(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())

		if team.getAtWarCount(True) > 0:
				return False

		return True


def canTriggerChampionUnit(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iUnit = argsList[2]

		player = gc.getPlayer(ePlayer)
		unit = player.getUnit(iUnit)

		if unit.isNone():
				return False

		if unit.getDamage() > 0:
				return False

		if unit.getExperience() < 3:
				return False

		iLeadership = gc.getInfoTypeForString('PROMOTION_LEADERSHIP')
		if unit.isHasPromotion(iLeadership):
				return False

		return True


def applyChampion(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		iLeadership = gc.getInfoTypeForString('PROMOTION_LEADERSHIP')

		unit.setHasPromotion(iLeadership, True)


def getHelpChampion(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		iLeadership = gc.getInfoTypeForString('PROMOTION_LEADERSHIP')

		szHelp = localText.getText("TXT_KEY_EVENT_CHAMPION_HELP", (unit.getNameKey(), gc.getPromotionInfo(iLeadership).getTextKey()))

		return szHelp

######## GOLD RUSH ###########


def canTriggerGoldRush(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)

		iIndustrial = gc.getInfoTypeForString('ERA_CLASSICAL')

		if player.getCurrentEra() != iIndustrial:
				return False

		return True

######## INFLUENZA ###########


def canTriggerInfluenza(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())

		iKlassik = gc.getInfoTypeForString('ERA_CLASSICAL')

		if player.getCurrentEra() <= iKlassik:
				return False

#    iMedicine1 = gc.getInfoTypeForString('TECH_MEDICINE1')
#    iMedicine2 = gc.getInfoTypeForString('TECH_MEDICINE2')
#    iMedicine3 = gc.getInfoTypeForString('TECH_MEDICINE3')
		iMedicine4 = gc.getInfoTypeForString('TECH_HEILKUNDE')

		if team.isHasTech(iMedicine4):
				szBuffer = localText.getText("TXT_KEY_EVENT_INFLUENZA_TEAM_HEILKUNDE", ("", ))
				CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_PILLAGE",
																 InterfaceMessageTypes.MESSAGE_TYPE_INFO, None, gc.getInfoTypeForString("COLOR_GREEN"), 0, 0, False, False)
				return False

		return True


def applyInfluenza2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		eventCity = player.getCity(kTriggeredData.iCityId)

		iMaxCities = player.getNumCities()

		iNumCities = 2 + gc.getGame().getSorenRandNum(iMaxCities, "Influenza event number of cities")

		listCities = []
		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				if loopCity.getPopulation() > 2:
						iDistance = plotDistance(eventCity.getX(), eventCity.getY(), loopCity.getX(), loopCity.getY())
						if iDistance > 0:
								listCities.append((iDistance, loopCity))
				(loopCity, iter) = player.nextCity(iter, False)

		listCities.sort()

		if iNumCities > len(listCities):
				iNumCities = len(listCities)

		for i in range(iNumCities):
				(iDist, loopCity) = listCities[i]
				loopCity.changePopulation(-2)
				szBuffer = localText.getText("TXT_KEY_EVENT_INFLUENZA_HIT_CITY", (loopCity.getNameKey(), ))
				CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_PILLAGE",
																 InterfaceMessageTypes.MESSAGE_TYPE_INFO, None, gc.getInfoTypeForString("COLOR_RED"), loopCity.getX(), loopCity.getY(), True, True)
				PAE_City.doCheckCityState(loopCity)


def getHelpInfluenza2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_INFLUENZA_HELP_2", (2, ))

		return szHelp

######## ANTELOPE ###########


def canTriggerAntelope(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iDeer = gc.getInfoTypeForString('BONUS_DEER')
		iHappyBonuses = 0
		# bDeer = False
		for i in range(gc.getNumBonusInfos()):
				bonus = gc.getBonusInfo(i)
				iNum = player.getNumAvailableBonuses(i)
				if iNum > 0:
						if bonus.getHappiness() > 0:
								iHappyBonuses += 1
								if iHappyBonuses > 5:
										return False
						if i == iDeer:
								return False

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if not plot.canHaveBonus(iDeer, False):
				return False

		return True


def doAntelope2(argsList):
		# Need this because camps are not normally allowed unless there is already deer.
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		if not plot.isNone():
				plot.setImprovementType(gc.getInfoTypeForString('IMPROVEMENT_CAMP'))

		return 1


def getHelpAntelope2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iCamp = gc.getInfoTypeForString('MPROVEMENT_CAMP')
		szHelp = localText.getText("TXT_KEY_EVENT_IMPROVEMENT_GROWTH", (gc.getImprovementInfo(iCamp).getTextKey(), ))

		return szHelp

######## HIYOSILVER ###########


def canTriggerHiyoSilver(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSilver = gc.getInfoTypeForString('BONUS_SILVER')
		iHappyBonuses = 0
		# bSilver = False
		for i in range(gc.getNumBonusInfos()):
				bonus = gc.getBonusInfo(i)
				iNum = player.getNumAvailableBonuses(i)
				if iNum > 0:
						if bonus.getHappiness() > 0:
								iHappyBonuses += 1
								if iHappyBonuses > 5:
										return False
						if i == iSilver:
								return False

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if not plot.canHaveBonus(iSilver, False):
				return False

		return True

######## WININGMONKS ###########


def canTriggerWiningMonks(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_WINE')) > 0:
				return False

		return True


def doWiningMonks2(argsList):
		#  Need this because wineries are not normally allowed unless there is already wine.
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		if not plot.isNone():
				plot.setImprovementType(gc.getInfoTypeForString('MPROVEMENT_WINERY'))

		return 1


def getHelpWiningMonks2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iImp = gc.getInfoTypeForString('MPROVEMENT_WINERY')
		szHelp = localText.getText("TXT_KEY_EVENT_IMPROVEMENT_GROWTH", (gc.getImprovementInfo(iImp).getTextKey(), ))

		return szHelp

######## ANCIENT OLYMPICS ###########


def doAncientOlympics2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		map = gc.getMap()

		for j in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(j)
				if loopPlayer is not None and not loopPlayer.isNone():
						if j != kTriggeredData.ePlayer and loopPlayer.isAlive() and not loopPlayer.isMinorCiv():
								for i in range(map.numPlots()):
										plot = map.plotByIndex(i)
										if not plot.isWater() and plot.getOwner() == kTriggeredData.ePlayer and plot.isAdjacentPlayer(j, True):
												loopPlayer.AI_changeMemoryCount(kTriggeredData.ePlayer, MemoryTypes.MEMORY_EVENT_GOOD_TO_US, 1)
												break

		return 1


def getHelpAncientOlympics2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_ANCIENTOLYMPICS_HELP_2", (1, ))

		return szHelp

######## HEROIC_GESTURE ###########


def canTriggerHeroicGesture(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		if not gc.getTeam(destPlayer.getTeam()).canChangeWarPeace(player.getTeam()):
				return False

		if gc.getTeam(destPlayer.getTeam()).AI_getWarSuccess(player.getTeam()) <= 0:
				return False

		if gc.getTeam(player.getTeam()).AI_getWarSuccess(destPlayer.getTeam()) <= 0:
				return False

		return True


def doHeroicGesture2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if destPlayer.isHuman():
				# this works only because it's a single-player only event
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(localText.getText("TXT_KEY_EVENT_HEROIC_GESTURE_OTHER_3", (player.getCivilizationAdjective(1), )))
				popupInfo.setData1(kTriggeredData.eOtherPlayer)
				popupInfo.setData2(kTriggeredData.ePlayer)
				popupInfo.setPythonModule("CvRandomEventInterface")
				popupInfo.setOnClickedPythonCallback("heroicGesture2Callback")
				popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_YES", ()), "")
				popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_NO", ()), "")
				popupInfo.addPopup(kTriggeredData.eOtherPlayer)
		else:
				destPlayer.forcePeace(kTriggeredData.ePlayer)
				destPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 1)
				player.AI_changeAttitudeExtra(kTriggeredData.eOtherPlayer, 1)

		return


def heroicGesture2Callback(argsList):
		iButton = argsList[0]
		iData1 = argsList[1]
		iData2 = argsList[2]
		# iData3 = argsList[3]
		# szText = argsList[4]
		# bOption1 = argsList[5]
		# bOption2 = argsList[6]

		if iButton == 0:
				destPlayer = gc.getPlayer(iData1)
				player = gc.getPlayer(iData2)
				destPlayer.forcePeace(iData2)
				destPlayer.AI_changeAttitudeExtra(iData2, 1)
				player.AI_changeAttitudeExtra(iData1, 1)

		return 0


def getHelpHeroicGesture2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		# Get help text
		szHelp = localText.getText("TXT_KEY_EVENT_ATTITUDE_GOOD", (1, destPlayer.getNameKey()))

		return szHelp

######## GREAT_MEDIATOR ###########


def canTriggerGreatMediator(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		if not gc.getTeam(player.getTeam()).canChangeWarPeace(destPlayer.getTeam()):
				return False

		if gc.getTeam(player.getTeam()).AI_getAtWarCounter(destPlayer.getTeam()) < 10:
				return False

		return True


def doGreatMediator2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if destPlayer.isHuman():
				# this works only because it's a single-player only event
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(localText.getText("TXT_KEY_EVENT_GREAT_MEDIATOR_OTHER_3", (player.getCivilizationAdjective(1), )))
				popupInfo.setData1(kTriggeredData.eOtherPlayer)
				popupInfo.setData2(kTriggeredData.ePlayer)
				popupInfo.setPythonModule("CvRandomEventInterface")
				popupInfo.setOnClickedPythonCallback("greatMediator2Callback")
				popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_YES", ()), "")
				popupInfo.addPythonButton(localText.getText("TXT_KEY_POPUP_NO", ()), "")
				popupInfo.addPopup(kTriggeredData.eOtherPlayer)
		else:
				gc.getTeam(player.getTeam()).makePeace(destPlayer.getTeam())
				destPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 1)
				player.AI_changeAttitudeExtra(kTriggeredData.eOtherPlayer, 1)

		return


def greatMediator2Callback(argsList):
		iButton = argsList[0]
		iData1 = argsList[1]
		iData2 = argsList[2]
		# iData3 = argsList[3]
		# szText = argsList[4]
		# bOption1 = argsList[5]
		# bOption2 = argsList[6]

		if iButton == 0:
				destPlayer = gc.getPlayer(iData1)
				player = gc.getPlayer(iData2)
				gc.getTeam(destPlayer.getTeam()).makePeace(player.getTeam())
				destPlayer.AI_changeAttitudeExtra(iData2, 1)
				player.AI_changeAttitudeExtra(iData1, 1)

		return 0


def getHelpGreatMediator2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		# Get help text
		szHelp = localText.getText("TXT_KEY_EVENT_ATTITUDE_GOOD", (1, destPlayer.getNameKey()))

		return szHelp

######## ANCIENT_TEXTS ###########


def doAncientTexts2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive() and iPlayer != kTriggeredData.ePlayer:
						loopTeam = gc.getTeam(loopPlayer.getTeam())
						if loopTeam.isHasMet(gc.getPlayer(kTriggeredData.ePlayer).getTeam()):
								loopPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 1)

		return


def getHelpAncientTexts2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_TRIGGER_ANCIENT_TEXTS_1", (1, ))

		return szHelp

######## THE_HUNS ###########


def canTriggerTheHuns(argsList):

		kTriggeredData = argsList[0]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Horseback Riding.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_HORSEBACK_RIDING_3')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		# # Can we build the counter unit?
		# iCounterUnitClass = gc.getInfoTypeForString('UNITCLASS_SPEARMAN')
		# iCounterUnit = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iCounterUnitClass)
		# if iCounterUnit == -1:
				# return False

		# (loopCity, iter) = player.firstCity(False)
		# bFound = False
		# while loopCity:
				# if loopCity.canTrain(iCounterUnit, False, False):
				# bFound = True
				# break

				# (loopCity, iter) = player.nextCity(iter, False)

		# if not bFound:
				# return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpTheHuns1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_THE_HUNS_HELP_1", ())

		return szHelp


def applyTheHuns1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Hun event location")])

		iNumUnits = map.getWorldSize() + 5

		iUnitType1 = gc.getInfoTypeForString('UNIT_HORSE_ARCHER_SCYTHS')
		iUnitType2 = gc.getInfoTypeForString('UNIT_MONGOL_KESHIK')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType1, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)
				barbPlayer.initUnit(iUnitType2, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)

######## THE_VANDALS ###########


def canTriggerTheVandals(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Buergersoldaten.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_BUERGERSOLDATEN')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		# Can we build the counter unit?
		iCounterUnitClass = gc.getInfoTypeForString('UNITCLASS_AXEMAN')
		iCounterUnit = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iCounterUnitClass)
		if iCounterUnit == -1:
				return False

		(loopCity, iter) = player.firstCity(False)
		bFound = False
		while(loopCity):
				if (loopCity.canTrain(iCounterUnit, False, False)):
						bFound = True
						break

				(loopCity, iter) = player.nextCity(iter, False)

		if not bFound:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpTheVandals1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_THE_VANDALS_HELP_1", ())

		return szHelp


def applyTheVandals1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Vandal event location")])

		iNumUnits = map.getWorldSize() + 5

		iUnitType = gc.getInfoTypeForString('UNIT_CELTIC_GALLIC_WARRIOR')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)


######## THE_GOTHS ###########

def canTriggerTheGoths(argsList):

		kTriggeredData = argsList[0]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Mathematics.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_MATHEMATICS')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#   At least one civ on the board must know Iron Working.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_KETTENPANZER')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpTheGoths1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_THE_GOTHS_HELP_1", ())

		return szHelp


def applyTheGoths1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Goth event location")])

		iNumUnits = map.getWorldSize() + 5

		iUnitType = gc.getInfoTypeForString('UNIT_STAMMESFUERST')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)


######## THE_PHILISTINES ###########

def canTriggerThePhilistines(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Monotheism.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_MONOTHEISM')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#   At least one civ on the board must know Breitschwert und Schild.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_BEWAFFNUNG4')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		# Can we build the counter unit?
		iCounterUnitClass = gc.getInfoTypeForString('UNITCLASS_AXEMAN')
		iCounterUnit = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iCounterUnitClass)
		if iCounterUnit == -1:
				return False

		(loopCity, iter) = player.firstCity(False)
		bFound = False
		while loopCity:
				if loopCity.canTrain(iCounterUnit, False, False):
						bFound = True
						break

				(loopCity, iter) = player.nextCity(iter, False)

		if not bFound:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpThePhilistines1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_THE_PHILISTINES_HELP_1", ())

		return szHelp


def applyThePhilistines1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Philistine event location")])

		iNumUnits = map.getWorldSize() + 3

		iUnitType = gc.getInfoTypeForString('UNIT_PHILISTER')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)


######## THE_VEDIC_ARYANS ###########

def canTriggerTheVedicAryans(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Polytheism.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_VASALLENTUM')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#   At least one civ on the board must know Archery.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_ARMOR')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		# Can we build the counter unit?
		iCounterUnitClass = gc.getInfoTypeForString('UNITCLASS_ARCHER')
		iCounterUnit = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iCounterUnitClass)
		if iCounterUnit == -1:
				return False

		(loopCity, iter) = player.firstCity(False)
		bFound = False
		while loopCity:
				if loopCity.canTrain(iCounterUnit, False, False):
						bFound = True
						break

				(loopCity, iter) = player.nextCity(iter, False)

		if not bFound:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpTheVedicAryans1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_THE_VEDIC_ARYANS_HELP_1", ())

		return szHelp


def applyTheVedicAryans1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if not listPlots:
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Vedic Aryan event location")])

		iNumUnits = map.getWorldSize() + 4

		iUnitType = gc.getInfoTypeForString('UNIT_RADSCHA')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)

######## SECURITY_TAX ###########


def canTriggerSecurityTax(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iWalls = gc.getInfoTypeForString('BUILDINGCLASS_WALLS')
		if player.getNumCities() > player.getBuildingClassCount(iWalls):
				return False

		return True


######## LITERACY ###########

def canTriggerLiteracy(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iLibrary = gc.getInfoTypeForString('BUILDINGCLASS_LIBRARY')
		if player.getNumCities() > player.getBuildingClassCount(iLibrary):
				return False

		return True

######## HORSE WHISPERING ###########


def canTriggerHorseWhispering(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpHorseWhispering1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		# map = gc.getMap()

		iNumStables = gc.getMap().getWorldSize() + 3
		szHelp = localText.getText("TXT_KEY_EVENT_HORSE_WHISPERING_HELP", (iNumStables, ))

		return szHelp


def canTriggerHorseWhisperingDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iStable = gc.getInfoTypeForString('BUILDINGCLASS_STABLE')
		if gc.getMap().getWorldSize() + 3 > player.getBuildingClassCount(iStable):
				return False

		return True


def getHelpHorseWhisperingDone1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		# map = gc.getMap()

		iNumUnits = gc.getMap().getWorldSize() + 2
		szHelp = localText.getText("TXT_KEY_EVENT_HORSE_WHISPERING_DONE_HELP_1", (iNumUnits, ))

		return szHelp


def applyHorseWhisperingDone1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		map = gc.getMap()
		plot = map.plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		iNumUnits = gc.getMap().getWorldSize() + 2
		iUnitClassType = gc.getInfoTypeForString('UNITCLASS_HORSE_ARCHER')
		iUnitType = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iUnitClassType)

		if iUnitType != -1:
				for i in range(iNumUnits):
						player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)

######## CLASSIC LITERATURE ###########


def canTriggerClassicLiterature(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpClassicLiterature1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iLibrariesRequired = gc.getMap().getWorldSize() + 2

		szHelp = localText.getText("TXT_KEY_EVENT_CLASSIC_LITERATURE_HELP_1", (iLibrariesRequired, ))

		return szHelp


def canTriggerClassicLiteratureDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iLibrary = gc.getInfoTypeForString('BUILDINGCLASS_LIBRARY')
		iBuildingsRequired = gc.getMap().getWorldSize() + 2
		if iBuildingsRequired > player.getBuildingClassCount(iLibrary):
				return False

		return True


def getHelpClassicLiteratureDone2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_CLASSIC_LITERATURE_DONE_HELP_2", ())

		return szHelp


def canApplyClassicLiteratureDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iEraAncient = gc.getInfoTypeForString('ERA_CLASSICAL')

		for iTech in range(gc.getNumTechInfos()):
				if gc.getTechInfo(iTech).getEra() == iEraAncient and player.canResearch(iTech, False):
						return True

		return False


def applyClassicLiteratureDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iEraAncient = gc.getInfoTypeForString('ERA_CLASSICAL')

		listTechs = []
		for iTech in range(gc.getNumTechInfos()):
				if gc.getTechInfo(iTech).getEra() == iEraAncient and player.canResearch(iTech, False):
						listTechs.append(iTech)

		if listTechs:
				iTech = listTechs[gc.getGame().getSorenRandNum(len(listTechs), "Classic Literature Event Tech selection")]
				gc.getTeam(player.getTeam()).setHasTech(iTech, True, kTriggeredData.ePlayer, True, True)


def getHelpClassicLiteratureDone3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSpecialist = gc.getInfoTypeForString('SPECIALIST_SCIENTIST', )
		iGreatLibrary = gc.getInfoTypeForString('BUILDING_GREAT_LIBRARY')

		szCityName = u""
		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iGreatLibrary):
				if loopCity.isHasBuilding(iGreatLibrary):
						szCityName = loopCity.getNameKey()
						break

				(loopCity, iter) = player.nextCity(iter, False)

		szHelp = localText.getText("TXT_KEY_EVENT_FREE_SPECIALIST", (1, gc.getSpecialistInfo(iSpecialist).getTextKey(), szCityName))

		return szHelp


def canApplyClassicLiteratureDone3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iGreatLibrary = gc.getInfoTypeForString('BUILDING_GREAT_LIBRARY')

		(loopCity, iter) = player.firstCity(False)
		while(loopCity):
				#if (loopCity.getNumRealBuilding(iGreatLibrary)):
				if (loopCity.isHasBuilding(iGreatLibrary)):
						return True

				(loopCity, iter) = player.nextCity(iter, False)

		return False


def applyClassicLiteratureDone3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSpecialist = gc.getInfoTypeForString('SPECIALIST_SCIENTIST', )
		iGreatLibrary = gc.getInfoTypeForString('BUILDING_GREAT_LIBRARY')

		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iGreatLibrary):
				if loopCity.isHasBuilding(iGreatLibrary):
						loopCity.changeFreeSpecialistCount(iSpecialist, 1)
						return

				(loopCity, iter) = player.nextCity(iter, False)

######## MASTER BLACKSMITH ###########


def canTriggerMasterBlacksmith(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpMasterBlacksmith1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iRequired = gc.getMap().getWorldSize() + 4

		szHelp = localText.getText("TXT_KEY_EVENT_MASTER_BLACKSMITH_HELP_1", (iRequired, player.getCity(kTriggeredData.iCityId).getNameKey()))

		return szHelp


def expireMasterBlacksmith1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)
		if city.isNone() or city.getOwner() != kTriggeredData.ePlayer:
				return True

		return False


def canTriggerMasterBlacksmithDone(argsList):
		kTriggeredData = argsList[0]
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iForge = gc.getInfoTypeForString('BUILDINGCLASS_FORGE')
		iBuildingsRequired = gc.getMap().getWorldSize() + 4
		if iBuildingsRequired > player.getBuildingClassCount(iForge):
				return False

		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		city = player.getCity(kOrigTriggeredData.iCityId)
		if city.isNone() or city.getOwner() != kTriggeredData.ePlayer:
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iCityId = kOrigTriggeredData.iCityId

		return True


def canApplyMasterBlacksmithDone1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iBonus = gc.getInfoTypeForString('BONUS_COPPER')
		city = player.getCity(kTriggeredData.iCityId)

		if city.isNone():
				return False

		map = gc.getMap()
		iBestValue = map.getGridWidth() + map.getGridHeight()
		bestPlot = None
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == kTriggeredData.ePlayer and plot.canHaveBonus(iBonus, False):
						iValue = plotDistance(city.getX(), city.getY(), plot.getX(), plot.getY())
						if iValue < iBestValue:
								iBestValue = iValue
								bestPlot = plot

		if bestPlot is None:
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iPlotX = bestPlot.getX()
		kActualTriggeredDataObject.iPlotY = bestPlot.getY()

		return True


def applyMasterBlacksmithDone1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		city = player.getCity(kTriggeredData.iCityId)

		iBonus = gc.getInfoTypeForString('BONUS_COPPER')
		plot.setBonusType(iBonus)

		szBuffer = localText.getText("TXT_KEY_MISC_DISCOVERED_NEW_RESOURCE", (gc.getBonusInfo(iBonus).getTextKey(), city.getNameKey()))
		CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_DISCOVERBONUS", InterfaceMessageTypes.MESSAGE_TYPE_MINOR_EVENT,
														 gc.getBonusInfo(iBonus).getButton(), gc.getInfoTypeForString("COLOR_WHITE"), plot.getX(), plot.getY(), True, True)


def canApplyMasterBlacksmithDone3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getStateReligion() == -1:
				return False

		return True

######## NATIONAL SPORTS LEAGUE ###########


def canTriggerSportsLeague(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpSportsLeague1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		iRequired = gc.getMap().getWorldSize() + 4
		iBuilding = gc.getInfoTypeForString('BUILDING_STATUE_OF_ZEUS')

		szHelp = localText.getText("TXT_KEY_EVENT_SPORTS_LEAGUE_HELP_1", (iRequired, gc.getBuildingInfo(iBuilding).getTextKey()))

		return szHelp


def canTriggerSportsLeagueDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iBuilding = gc.getInfoTypeForString('BUILDINGCLASS_STADION')
		iBuildingsRequired = gc.getMap().getWorldSize() + 4
		if iBuildingsRequired > player.getBuildingClassCount(iBuilding):
				return False

		return True


def canApplySportsLeagueDone3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iZeus = gc.getInfoTypeForString('BUILDING_STATUE_OF_ZEUS')

		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iZeus):
				if loopCity.isHasBuilding(iZeus):
						return True

				(loopCity, iter) = player.nextCity(iter, False)

		return False

######## SECRET_KNOWLEDGE ###########


def getHelpSecretKnowledge2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		szHelp = localText.getText("TXT_KEY_EVENT_YIELD_CHANGE_BUILDING", (gc.getBuildingInfo(kTriggeredData.eBuilding).getTextKey(), u"+4[ICON_CULTURE]"))

		return szHelp


def applySecretKnowledge2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		city = player.getCity(kTriggeredData.iCityId)
		city.setBuildingCommerceChange(gc.getBuildingInfo(kTriggeredData.eBuilding).getBuildingClassType(), CommerceTypes.COMMERCE_CULTURE, 4)

######## EXPERIENCED_CAPTAIN ###########


def canTriggerExperiencedCaptain(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		if unit.isNone():
				return False

		if unit.getExperience() < 7:
				return False

		return True

######## GREED ###########


def canTriggerGreed(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)
		otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		if not gc.getTeam(player.getTeam()).canChangeWarPeace(otherPlayer.getTeam()):
				return False

		listBonuses = []
		iIron = gc.getInfoTypeForString('BONUS_IRON')
		if 0 == player.getNumAvailableBonuses(iIron):
				listBonuses.append(iIron)
		iHorse = gc.getInfoTypeForString('BONUS_HORSE')
		if 0 == player.getNumAvailableBonuses(iHorse):
				listBonuses.append(iHorse)
		iCopper = gc.getInfoTypeForString('BONUS_COPPER')
		if 0 == player.getNumAvailableBonuses(iCopper):
				listBonuses.append(iCopper)
		iZinn = gc.getInfoTypeForString('BONUS_ZINN')
		if 0 == player.getNumAvailableBonuses(iZinn):
				listBonuses.append(iZinn)

		map = gc.getMap()
		bFound = False
		listPlots = []
		for iBonus in listBonuses:
				for i in range(map.numPlots()):
						loopPlot = map.plotByIndex(i)
						if loopPlot.getOwner() == kTriggeredData.eOtherPlayer and loopPlot.getBonusType(player.getTeam()) == iBonus and loopPlot.isRevealed(player.getTeam(), False) and not loopPlot.isWater():
								listPlots.append(loopPlot)
								bFound = True
				if bFound:
						break

		if not bFound:
				return False

		plot = listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Greed event plot selection")]

		if -1 == getGreedUnit(player, plot):
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iPlotX = plot.getX()
		kActualTriggeredDataObject.iPlotY = plot.getY()

		return True


def getHelpGreed1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		iBonus = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY).getBonusType(player.getTeam())

		iTurns = gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent()

		szHelp = localText.getText("TXT_KEY_EVENT_GREED_HELP_1", (otherPlayer.getCivilizationShortDescriptionKey(), gc.getBonusInfo(iBonus).getTextKey(), iTurns))

		return szHelp


def expireGreed1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)
		# otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		if plot.getOwner() == kTriggeredData.ePlayer or plot.getOwner() == -1:
				return False

		if gc.getGame().getGameTurn() >= kTriggeredData.iTurn + gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent():
				return True

		if plot.getOwner() != kTriggeredData.eOtherPlayer:
				return True

		return False


def canTriggerGreedDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))
		plot = gc.getMap().plot(kOrigTriggeredData.iPlotX, kOrigTriggeredData.iPlotY)

		if plot.getOwner() != kOrigTriggeredData.ePlayer:
				return False

		if -1 == getGreedUnit(player, plot):
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iPlotX = kOrigTriggeredData.iPlotX
		kActualTriggeredDataObject.iPlotY = kOrigTriggeredData.iPlotY
		kActualTriggeredDataObject.eOtherPlayer = kOrigTriggeredData.eOtherPlayer

		return True


def getGreedUnit(player, plot):
		iBonus = plot.getBonusType(player.getTeam())
		iBestValue = 0
		iBestUnit = -1
		for iUnitClass in range(gc.getNumUnitClassInfos()):
				iUnit = gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationUnits(iUnitClass)
				if iUnit != -1 and player.canTrain(iUnit, False, False) and (gc.getUnitInfo(iUnit).getDomainType() == DomainTypes.DOMAIN_LAND):
						iValue = 0
						if gc.getUnitInfo(iUnit).getPrereqAndBonus() == iBonus:
								iValue = player.AI_unitValue(iUnit, UnitAITypes.UNITAI_ATTACK, plot.area())
						else:
								for j in range(gc.getNUM_UNIT_PREREQ_OR_BONUSES()):
										if gc.getUnitInfo(iUnit).getPrereqOrBonuses(j) == iBonus:
												iValue = player.AI_unitValue(iUnit, UnitAITypes.UNITAI_ATTACK, plot.area())
												break
						if iValue > iBestValue:
								iBestValue = iValue
								iBestUnit = iUnit

		return iBestUnit


def getHelpGreedDone1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iNumUnits = gc.getMap().getWorldSize() + 4
		iUnitType = getGreedUnit(player, plot)
		szHelp = ""

		if iUnitType != -1:
				szHelp = localText.getText("TXT_KEY_EVENT_GREED_DONE_HELP_1", (iNumUnits, gc.getUnitInfo(iUnitType).getTextKey()))

		return szHelp


def applyGreedDone1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iUnitType = getGreedUnit(player, plot)
		iNumUnits = gc.getMap().getWorldSize() + 4

		if iUnitType != -1:
				for i in range(iNumUnits):
						player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)


######## WAR CHARIOTS ###########

def canTriggerWarChariots(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.eReligion = ReligionTypes(player.getStateReligion())

		return True


def getHelpWarChariots1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumUnits = gc.getMap().getWorldSize() + 8
		szHelp = localText.getText("TXT_KEY_EVENT_WAR_CHARIOTS_HELP_1", (iNumUnits, ))

		return szHelp


def canTriggerWarChariotsDone(argsList):
		kTriggeredData = argsList[0]
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iNumUnits = gc.getMap().getWorldSize() + 8
		iUnitClassType1 = gc.getInfoTypeForString('UNITCLASS_CHARIOT')
		iUnitClassType2 = gc.getInfoTypeForString('UNITCLASS_CHARIOT_ARCHER')
		iUnitClassType3 = gc.getInfoTypeForString('UNITCLASS_WAR_CHARIOT')
		if player.getUnitClassCount(iUnitClassType1) + player.getUnitClassCount(iUnitClassType2) + player.getUnitClassCount(iUnitClassType3) < iNumUnits:
				return False

		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))
		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.eReligion = kOrigTriggeredData.eReligion

		return True


def getHelpWarChariotsDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSpecialist = gc.getInfoTypeForString('SPECIALIST_GREAT_GENERAL', )
		iStall = gc.getInfoTypeForString('BUILDING_STABLE')
		iProvinzpalast = gc.getInfoTypeForString('BUILDING_PROVINZPALAST')

		szCityName = u""
		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iStall) and loopCity.getNumRealBuilding(iProvinzpalast):
				if loopCity.isHasBuilding(iStall) and loopCity.isHasBuilding(iProvinzpalast):
						szCityName = loopCity.getNameKey()
						break

				(loopCity, iter) = player.nextCity(iter, False)

		szHelp = localText.getText("TXT_KEY_EVENT_FREE_SPECIALIST", (1, gc.getSpecialistInfo(iSpecialist).getTextKey(), szCityName))

		return szHelp


def canApplyWarChariotsDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iStall = gc.getInfoTypeForString('BUILDING_STABLE')
		iProvinzpalast = gc.getInfoTypeForString('BUILDING_PROVINZPALAST')

		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iStall) and loopCity.getNumRealBuilding(iProvinzpalast):
				if loopCity.isHasBuilding(iStall) and loopCity.isHasBuilding(iProvinzpalast):
						return True

				(loopCity, iter) = player.nextCity(iter, False)

		return False


def applyWarChariotsDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iSpecialist = gc.getInfoTypeForString('SPECIALIST_GREAT_GENERAL', )
		iStall = gc.getInfoTypeForString('BUILDING_STABLE')
		iProvinzpalast = gc.getInfoTypeForString('BUILDING_PROVINZPALAST')

		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				#if loopCity.getNumRealBuilding(iStall) and loopCity.getNumRealBuilding(iProvinzpalast):
				if loopCity.isHasBuilding(iStall) and loopCity.isHasBuilding(iProvinzpalast):
						loopCity.changeFreeSpecialistCount(iSpecialist, 1)
						# return # soll jede Stadt mit Provinzpalast und Stall bekommen

				(loopCity, iter) = player.nextCity(iter, False)

######## ELITE SWORDSMEN ###########


def getHelpEliteSwords1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumUnits = gc.getMap().getWorldSize() + 8
		szHelp = localText.getText("TXT_KEY_EVENT_ELITE_SWORDS_HELP_1", (iNumUnits, ))

		return szHelp


def canTriggerEliteSwordsDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iNumUnits = gc.getMap().getWorldSize() + 8
		iUnitClassType1 = gc.getInfoTypeForString('UNITCLASS_KURZSCHWERT')
		iUnitClassType2 = gc.getInfoTypeForString('UNITCLASS_SCHILDTRAEGER')
		iUnitClassType3 = gc.getInfoTypeForString('UNITCLASS_FOEDERATI')
		iUnits = player.getUnitClassCount(iUnitClassType1) + player.getUnitClassCount(iUnitClassType2) + player.getUnitClassCount(iUnitClassType3)
		if iUnits < iNumUnits:
				return False

		return True


def canApplyEliteSwordsDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iCivic = gc.getInfoTypeForString('CIVIC_ROYAL')

		if player.isCivic(iCivic):
				return True

		return False

######## WARSHIPS ###########


def canTriggerWarships(argsList):
		# kTriggeredData = argsList[0]

		map = gc.getMap()
		iNumWater = 0

		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)

				if plot.isWater():
						iNumWater += 1

				if 100 * iNumWater >= 20 * map.numPlots():
						return True

		return False


def getHelpWarships1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumUnits = gc.getMap().getWorldSize() + 8

		iBuilding = gc.getInfoTypeForString('BUILDING_GREAT_LIGHTHOUSE')
		szHelp = localText.getText("TXT_KEY_EVENT_WARSHIPS_HELP_1", (iNumUnits, gc.getBuildingInfo(iBuilding).getTextKey()))

		return szHelp


def canTriggerWarshipsDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iNumUnits = gc.getMap().getWorldSize() + 8
		iUnitClassType = gc.getInfoTypeForString('UNITCLASS_TRIREME')

		if player.getUnitClassCount(iUnitClassType) < iNumUnits:
				return False

		return True


def canApplyWarshipsDone2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iBuilding = gc.getInfoTypeForString('BUILDING_GREAT_LIGHTHOUSE')
		if player.getBuildingClassCount(gc.getBuildingInfo(iBuilding).getBuildingClassType()) == 0:
				return False

		return True

######## Great Beast ########


def doGreatBeast3(argsList):
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		(loopCity, iter) = player.firstCity(False)
		while loopCity:
				if loopCity.isHasReligion(kTriggeredData.eReligion):
						loopCity.changeHappinessTimer(40)
				(loopCity, iter) = player.nextCity(iter, False)


def getHelpGreatBeast3(argsList):
		kTriggeredData = argsList[1]
		religion = gc.getReligionInfo(kTriggeredData.eReligion)

		szHelp = localText.getText("TXT_KEY_EVENT_GREAT_BEAST_3_HELP", (gc.getDefineINT("TEMP_HAPPY"), 40, religion.getChar()))

		return szHelp

####### Immigrants ########


def canTriggerImmigrantCity(argsList):
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
				return False

		if (city.happyLevel() - city.unhappyLevel(0) < 1) or (city.goodHealth() - city.badHealth(True) < 1):
				return False

		if city.getCommerceRateTimes100(CommerceTypes.COMMERCE_CULTURE) < 5500:
				return False

####### Controversial Philosopher ######


def canTriggerControversialPhilosopherCity(argsList):
		ePlayer = argsList[1]
		iCity = argsList[2]

		player = gc.getPlayer(ePlayer)
		city = player.getCity(iCity)

		if city.isNone():
				return False
		if not city.isCapital():
				return False
		if city.getCommerceRateTimes100(CommerceTypes.COMMERCE_RESEARCH) < 3500:
				return False

		return True

######## Preaching Researcher #######


def canTriggerPreachingResearcherCity(argsList):
		iCity = argsList[2]

		player = gc.getPlayer(argsList[1])
		city = player.getCity(iCity)

		#if city.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_GYMNASION")) or city.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_SCHULE")):
		if city.isHasBuilding(gc.getInfoTypeForString("BUILDING_GYMNASION")) or city.isHasBuilding(gc.getInfoTypeForString("BUILDING_SCHULE")):
				return True
		return False

######## Dissident Priest (Egyptian event) #######


def canTriggerDissidentPriestCity(argsList):
		iCity = argsList[2]

		player = gc.getPlayer(argsList[1])
		city = player.getCity(iCity)

		if city.isGovernmentCenter():
				return False
		if city.getCommerceRateTimes100(CommerceTypes.COMMERCE_CULTURE) < 3000:
				return False
		if player.getStateReligion() != -1:
				return False

		return True

######## ABRAHAM ###########


def canTriggerAbraham(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_ISRAEL"):
				return True
		return False

######## GROSSESAQUEDUCT ###########


def canTriggerGrossesAqueduct(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpGrossesAqueduct1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		# map = gc.getMap()

		iNumGrossesAqueduct = gc.getMap().getWorldSize() + 4
		szHelp = localText.getText("TXT_KEY_EVENT_GROSSES_AQUEDUCT_HELP", (iNumGrossesAqueduct, ))

		return szHelp


def canTriggerGrossesAqueductDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iGrossesAqueduct = gc.getInfoTypeForString('BUILDINGCLASS_AQUEDUCT')
		if gc.getMap().getWorldSize() + 4 > player.getBuildingClassCount(iGrossesAqueduct):
				return False

		return True

######## HUNTER ###########


def canTriggerHunterUnit(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iUnit = argsList[2]

		player = gc.getPlayer(ePlayer)
		unit = player.getUnit(iUnit)

		if unit.isNone():
				return False

		iSentry = gc.getInfoTypeForString('PROMOTION_SENTRY')
		if unit.isHasPromotion(iSentry):
				return False

		iWildlife = gc.getInfoTypeForString('PROMOTION_WILDLIFE')
		if unit.isHasPromotion(iWildlife):
				return True

		return False


def applyHunter(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		iSentry = gc.getInfoTypeForString('PROMOTION_SENTRY')

		unit.setHasPromotion(iSentry, True)


def getHelpHunter(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		iSentry = gc.getInfoTypeForString('PROMOTION_SENTRY')

		szHelp = localText.getText("TXT_KEY_EVENT_HUNTER_HELP", (unit.getNameKey(), gc.getPromotionInfo(iSentry).getTextKey()))

		return szHelp

######## KILIKIEN ###########


def canTriggerKilikien(argsList):

		kTriggeredData = argsList[0]
		# pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		map = gc.getMap()

#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

#   At least one civ on the board must know Sailing.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_WARSHIPS2')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

#        Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and plot.isWater() and not plot.isImpassable() and not plot.getNumUnits() > 0 and not plot.isLake() and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpKilikien1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_KILIKIEN_HELP_1", ())

		return szHelp


def applyKilikien1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# pPlayer = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and plot.isWater() and not plot.isImpassable() and not plot.getNumUnits() > 0 and not plot.isLake() and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Kilikien event location")])

		iNumUnit1 = map.getWorldSize() + 2

		iUnitType1 = gc.getInfoTypeForString('UNIT_KILIKIEN')
		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnit1):
				barbPlayer.initUnit(iUnitType1, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)

######## MOOR ###########
def canTriggerMoor(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		if unit.isNone(): return False
		if unit.getImmobileTimer() > 0: return False
		if unit.plot().isRoute(): return False
		if unit.plot().getImprovementType() != -1: return False
		if unit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_SUMPF1")): return False
		if unit.plot().isCity(): return False

		return True

######## MOORPROMO ###########
def canTriggerMoorPromo(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		if unit.isNone(): return False
		if unit.getExperience() < 5: return False
		if unit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_SUMPF1")): return False
		if unit.plot().isCity(): return False

		return True

def canTriggerMoorPromoUnit(argsList):
		# eTrigger = argsList[0]
		ePlayer = argsList[1]
		iUnit = argsList[2]

		player = gc.getPlayer(ePlayer)
		unit = player.getUnit(iUnit)

		if unit.isNone(): return False
		if unit.getExperience() < 7: return False
		if unit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_SUMPF1")): return False
		if unit.plot().isCity(): return False

		return True

def applyMoorPromo(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)
		unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_SUMPF1"), True)

def getHelpMoorPromo(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		#iSumpf = gc.getInfoTypeForString('PROMOTION_SUMPF1')
		iSumpf = gc.getInfoTypeForString("PROMOTION_SUMPF1")

		szHelp = localText.getText("TXT_KEY_EVENT_MOORPROMO_HELP", (unit.getNameKey(), gc.getPromotionInfo(iSumpf).getTextKey()))

		return szHelp

######## Leprakolo ###########


def canTriggerLeprakolo(argsList):
		kTriggeredData = argsList[0]

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		return True


def getHelpLeprakolo1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumLeprakolo = gc.getMap().getWorldSize() + 2
		szHelp = localText.getText("TXT_KEY_EVENT_LEPRAKOLO_HELP", (iNumLeprakolo, ))

		return szHelp


def canTriggerLeprakoloDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iLeprakolo = gc.getInfoTypeForString('BUILDINGCLASS_LEPRAKOLONIE')
		if gc.getMap().getWorldSize() + 2 > player.getBuildingClassCount(iLeprakolo):
				return False

		return True

######## PIRATEN ###########


def canTriggerPiraten(argsList):

		kTriggeredData = argsList[0]
		# pPlayer = gc.getPlayer(kTriggeredData.ePlayer)

#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

#   At least one civ on the board must know Piracy.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_PIRACY')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

#   Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and plot.isWater() and not plot.isImpassable() and not plot.getNumUnits() > 0 and not plot.isLake() and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpPiraten1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_PIRATEN_HELP_1", ())

		return szHelp


def applyPiraten1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and plot.isWater() and not plot.isImpassable() and not plot.getNumUnits() > 0 and not plot.isLake() and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if 0 == len(listPlots):
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Piraten event location")])

		iNumUnit1 = map.getWorldSize() + 4

		iTech1 = gc.getInfoTypeForString('TECH_RUDERER2')
		iTech2 = gc.getInfoTypeForString('TECH_RUDERER3')
		iTech3 = gc.getInfoTypeForString('TECH_WARSHIPS2')
		if gc.getTeam(pPlayer.getTeam()).isHasTech(iTech3):
				iUnitType1 = gc.getInfoTypeForString('UNIT_PIRAT_LIBURNE')
		elif gc.getTeam(pPlayer.getTeam()).isHasTech(iTech2):
				iUnitType1 = gc.getInfoTypeForString('UNIT_PIRAT_TRIREME')
		elif gc.getTeam(pPlayer.getTeam()).isHasTech(iTech1):
				iUnitType1 = gc.getInfoTypeForString('UNIT_PIRAT_BIREME')
		else:
				iUnitType1 = gc.getInfoTypeForString('UNIT_PIRAT_KONTERE')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnit1):
				barbPlayer.initUnit(iUnitType1, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)

######## Spartacus ###########


def canTriggerSpartacus(argsList):

		kTriggeredData = argsList[0]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		#   If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Mathematics.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_GLADIATOR2')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == kTriggeredData.ePlayer and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False


def getHelpSpartacus1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_SPARTACUS_HELP_1", ())

		return szHelp


def applySpartacus1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == kTriggeredData.ePlayer and not plot.isWater() and not plot.isImpassable() and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if not listPlots:
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Spartacus event location")])

		iNumUnits = map.getWorldSize() + 3

		iUnitType = gc.getInfoTypeForString('UNIT_GLADIATOR')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)

######## TROJA ###########


def doTroja2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		for iLoopPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iLoopPlayer)
				if loopPlayer.isAlive() and loopPlayer.getStateReligion() == player.getStateReligion():
						loopPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 1)
						player.AI_changeAttitudeExtra(iLoopPlayer, 2)

		return 1


def getHelpTroja2(argsList):
		# iEvent = argsList[0]
		# event = gc.getEventInfo(iEvent)
		kTriggeredData = argsList[1]
		religion = gc.getReligionInfo(kTriggeredData.eReligion)

		szHelp = localText.getText("TXT_KEY_EVENT_TROJA_HELP_2", (1, religion.getChar()))

		return szHelp


def doTroja3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# destPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		for iLoopPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iLoopPlayer)
				if loopPlayer.isAlive() and loopPlayer.getStateReligion() == player.getStateReligion():
						loopPlayer.AI_changeAttitudeExtra(kTriggeredData.ePlayer, 3)
						player.AI_changeAttitudeExtra(iLoopPlayer, 3)

		return 1


def getHelpTroja3(argsList):
		# iEvent = argsList[0]
		# event = gc.getEventInfo(iEvent)
		kTriggeredData = argsList[1]
		religion = gc.getReligionInfo(kTriggeredData.eReligion)

		szHelp = localText.getText("TXT_KEY_EVENT_TROJA_HELP_3", (1, religion.getChar()))

		return szHelp

######## ZAUBERTRANK ###########


def canTriggerZaubertrank(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_CELT"):
				return True
		if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_GALLIEN"):
				return True
		return False

######## OREICHALKOS ###########


def canTriggerOreichalkos(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iOreichalkos = gc.getInfoTypeForString('BONUS_OREICHALKOS')
		if player.getNumAvailableBonuses(iOreichalkos) > 0:
				return False

		return True


def doOreichalkos2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		city = player.getCity(kTriggeredData.iCityId)

		iOreichalkos = gc.getInfoTypeForString('BONUS_OREICHALKOS')
		plot.setBonusType(iOreichalkos)

		szBuffer = localText.getText("TXT_KEY_MISC_DISCOVERED_NEW_RESOURCE", (gc.getBonusInfo(iOreichalkos).getTextKey(), city.getNameKey()))
		CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_DISCOVERBONUS", InterfaceMessageTypes.MESSAGE_TYPE_MINOR_EVENT,
														 gc.getBonusInfo(iOreichalkos).getButton(), gc.getInfoTypeForString("COLOR_WHITE"), plot.getX(), plot.getY(), True, True)


def getHelpOreichalkos2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iBonus = gc.getInfoTypeForString('BONUS_OREICHALKOS')
		szHelp = localText.getText("TXT_KEY_EVENT_GET_BONUS_HELP", (gc.getBonusInfo(iBonus).getTextKey(), ""))

		return szHelp

######## MAGNETIT ###########


def canTriggerMagnetit(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iMagnetit = gc.getInfoTypeForString('BONUS_MAGNETIT')
		if player.getNumAvailableBonuses(iMagnetit) > 0:
				return False

		return True


def doMagnetit2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		city = player.getCity(kTriggeredData.iCityId)

		iMagnetit = gc.getInfoTypeForString('BONUS_MAGNETIT')
		plot.setBonusType(iMagnetit)

		szBuffer = localText.getText("TXT_KEY_MISC_DISCOVERED_NEW_RESOURCE", (gc.getBonusInfo(iMagnetit).getTextKey(), city.getNameKey()))
		CyInterface().addMessage(kTriggeredData.ePlayer, False, gc.getEVENT_MESSAGE_TIME(), szBuffer, "AS2D_DISCOVERBONUS", InterfaceMessageTypes.MESSAGE_TYPE_MINOR_EVENT,
														 gc.getBonusInfo(iMagnetit).getButton(), gc.getInfoTypeForString("COLOR_WHITE"), plot.getX(), plot.getY(), True, True)


def getHelpMagnetit2(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iBonus = gc.getInfoTypeForString('BONUS_MAGNETIT')
		szHelp = localText.getText("TXT_KEY_EVENT_GET_BONUS_HELP", (gc.getBonusInfo(iBonus).getTextKey(), ""))

		return szHelp

######## FRAUENHAAR ###########


def canTriggerFrauenhaar(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_CELT"):
				return True
		if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_GALLIEN"):
				return True
		return False

######## ARCHER ###########


def getHelpArcher1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumUnits = gc.getWorldInfo(gc.getMap().getWorldSize()).getDefaultPlayers() + 5
		szHelp = localText.getText("TXT_KEY_EVENT_ARCHER_HELP_1", (iNumUnits, ))

		return szHelp


def canTriggerArcherDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iNumUnits = gc.getWorldInfo(gc.getMap().getWorldSize()).getDefaultPlayers() + 5
		iUnitClass = gc.getInfoTypeForString('UNITCLASS_REFLEX_ARCHER')
		iUnits = player.getUnitClassCount(iUnitClass)
		if iUnits < iNumUnits:
				return False

		return True

######## ELEFANTEN ###########


def getHelpElefanten1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumUnits = gc.getMap().getWorldSize() + 5
		szHelp = localText.getText("TXT_KEY_EVENT_ELEFANTEN_HELP_1", (iNumUnits, ))

		return szHelp


def canTriggerElefantenDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iNumUnits = gc.getMap().getWorldSize() + 5
		iUnitClass = gc.getInfoTypeForString('UNITCLASS_WAR_ELEPHANT')
		iUnits = player.getUnitClassCount(iUnitClass)
		if iUnits < iNumUnits:
				return False

		return True

#### PROVINZHS ####


def canTriggerProvinzHS(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		if player.getNumCities() < 10:
				return False

		return True


def getHelpProvinzHS1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iNumProvinzHS = max(1,gc.getMap().getWorldSize() - 1)
		szHelp = localText.getText("TXT_KEY_EVENT_PROVINZHS_HELP", (iNumProvinzHS, ))

		return szHelp


def canTriggerProvinzHSDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iProvinzHS = gc.getInfoTypeForString('BUILDINGCLASS_PROVINZPALAST')
		iProvinzHSRequired = max(1,gc.getMap().getWorldSize() - 1)
		if iProvinzHSRequired > player.getBuildingClassCount(iProvinzHS):
				return False

		return True

#### KASTELL ####


def canTriggerKastell(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		# if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and player.isHuman(): return False

		if player.getNumCities() > 5:
				if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_ROME"):
						return True
				if player.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_ETRUSCANS"):
						return True

		return False


def getHelpKastell1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		iKastellRequired = gc.getMap().getWorldSize() + 1
		szHelp = localText.getText("TXT_KEY_EVENT_KASTELL_HELP", (iKastellRequired, ))

		return szHelp


def canTriggerKastellDone(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		iKastell = gc.getInfoTypeForString("IMPROVEMENT_KASTELL")
		iKastellRequired = gc.getMap().getWorldSize() + 1
		if iKastellRequired > player.getImprovementCount(iKastell):
				return False

		return True


def applyKastellDone1(argsList):
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())

		iKastell = gc.getInfoTypeForString("IMPROVEMENT_KASTELL")
		team.changeImprovementYieldChange(iKastell, 1, 2)


def applyKastellDone2(argsList):
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())

		iKastell = gc.getInfoTypeForString("IMPROVEMENT_KASTELL")
		team.changeImprovementYieldChange(iKastell, 2, 2)


######## Isis ###########

def canTriggerIsis(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)

		#city = gc.getGame().getHeadquarters(kTriggeredData.eCorporation)
		# if None == city or city.isNone():
		#        return False

		# Hack to remember the number of cities you already have with the Corporation
		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iOtherPlayerCityId = gc.getGame().countCorporationLevels(kTriggeredData.eCorporation)
		kActualTriggeredDataObject.iCityId = city.getID()
		kActualTriggeredDataObject.iPlotX = city.getX()
		kActualTriggeredDataObject.iPlotY = city.getY()

		bFound = False
		for iBuilding in range(gc.getNumBuildingInfos()):
				if gc.getBuildingInfo(iBuilding).getFoundsCorporation() == kTriggeredData.eCorporation:
						kActualTriggeredDataObject.eBuilding = BuildingTypes(iBuilding)
						bFound = True
						break

		if not bFound:
				return False

		return True

def getHelpIsis1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		#iNumCities = gc.getWorldInfo(gc.getMap().getWorldSize()).getDefaultPlayers() + 5
		iNumCities = gc.getMap().getWorldSize() + 4
		szHelp = localText.getText("TXT_KEY_EVENT_ISIS_HELP_1", (gc.getCorporationInfo(kTriggeredData.eCorporation).getTextKey(), iNumCities))
		return szHelp

def canTriggerIsisDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		iNumCitiesRequired = gc.getMap().getWorldSize() + 4  # + kOrigTriggeredData.iOtherPlayerCityId

		if iNumCitiesRequired > gc.getGame().countCorporationLevels(kOrigTriggeredData.eCorporation):
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.eCorporation = kOrigTriggeredData.eCorporation
		kActualTriggeredDataObject.eBuilding = kOrigTriggeredData.eBuilding
		kActualTriggeredDataObject.iCityId = kOrigTriggeredData.iCityId
		kActualTriggeredDataObject.iPlotX = kOrigTriggeredData.iPlotX
		kActualTriggeredDataObject.iPlotY = kOrigTriggeredData.iPlotY

		return True


######## Mithras ###########

def canTriggerMithras(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)

		#city = gc.getGame().getHeadquarters(kTriggeredData.eCorporation)
		# if None == city or city.isNone():
		#        return False

		# Hack to remember the number of cities you already have with the Corporation
		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iOtherPlayerCityId = gc.getGame().countCorporationLevels(kTriggeredData.eCorporation)
		kActualTriggeredDataObject.iCityId = city.getID()
		kActualTriggeredDataObject.iPlotX = city.getX()
		kActualTriggeredDataObject.iPlotY = city.getY()

		bFound = False
		for iBuilding in range(gc.getNumBuildingInfos()):
				if gc.getBuildingInfo(iBuilding).getFoundsCorporation() == kTriggeredData.eCorporation:
						kActualTriggeredDataObject.eBuilding = BuildingTypes(iBuilding)
						bFound = True
						break

		if not bFound:
				return False

		return True

def getHelpMithras1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		iNumCities = gc.getMap().getWorldSize() + 4
		szHelp = localText.getText("TXT_KEY_EVENT_MITHRAS_HELP_1", (gc.getCorporationInfo(kTriggeredData.eCorporation).getTextKey(), iNumCities))
		return szHelp

def canTriggerMithrasDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		iNumCitiesRequired = gc.getMap().getWorldSize() + 4  # + kOrigTriggeredData.iOtherPlayerCityId

		if iNumCitiesRequired > gc.getGame().countCorporationLevels(kOrigTriggeredData.eCorporation):
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.eCorporation = kOrigTriggeredData.eCorporation
		kActualTriggeredDataObject.eBuilding = kOrigTriggeredData.eBuilding
		kActualTriggeredDataObject.iCityId = kOrigTriggeredData.iCityId
		kActualTriggeredDataObject.iPlotX = kOrigTriggeredData.iPlotX
		kActualTriggeredDataObject.iPlotY = kOrigTriggeredData.iPlotY

		return True


######## Helle ###########

def canTriggerHelle(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)

		#city = gc.getGame().getHeadquarters(kTriggeredData.eCorporation)
		# if None == city or city.isNone():
		#        return False

		# Hack to remember the number of cities you already have with the Corporation
		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.iOtherPlayerCityId = gc.getGame().countCorporationLevels(kTriggeredData.eCorporation)
		kActualTriggeredDataObject.iCityId = city.getID()
		kActualTriggeredDataObject.iPlotX = city.getX()
		kActualTriggeredDataObject.iPlotY = city.getY()

		bFound = False
		for iBuilding in range(gc.getNumBuildingInfos()):
				if gc.getBuildingInfo(iBuilding).getFoundsCorporation() == kTriggeredData.eCorporation:
						kActualTriggeredDataObject.eBuilding = BuildingTypes(iBuilding)
						bFound = True
						break

		if not bFound:
				return False

		return True

def getHelpHelle1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		iNumCities = gc.getMap().getWorldSize() + 4
		szHelp = localText.getText("TXT_KEY_EVENT_HELLE_HELP_1", (gc.getCorporationInfo(kTriggeredData.eCorporation).getTextKey(), iNumCities))
		return szHelp

def canTriggerHelleDone(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))

		iNumCitiesRequired = gc.getMap().getWorldSize() + 4  # + kOrigTriggeredData.iOtherPlayerCityId

		if iNumCitiesRequired > gc.getGame().countCorporationLevels(kOrigTriggeredData.eCorporation):
				return False

		kActualTriggeredDataObject = player.getEventTriggered(kTriggeredData.iId)
		kActualTriggeredDataObject.eCorporation = kOrigTriggeredData.eCorporation
		kActualTriggeredDataObject.eBuilding = kOrigTriggeredData.eBuilding
		kActualTriggeredDataObject.iCityId = kOrigTriggeredData.iCityId
		kActualTriggeredDataObject.iPlotX = kOrigTriggeredData.iPlotX
		kActualTriggeredDataObject.iPlotY = kOrigTriggeredData.iPlotY

		return True


######## MEUTEREI ###########

def canTriggerMeuterei(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		unit = player.getUnit(kTriggeredData.iUnitId)

		if unit is None or unit.isNone():
				return False

		iLoyal = gc.getInfoTypeForString('PROMOTION_LOYALITAT')
		if unit.isHasPromotion(iLoyal):
				return False

		return True


def applyMeuterei1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# player = gc.getPlayer(kTriggeredData.ePlayer)

		iUnitType = gc.getInfoTypeForString('UNIT_TRIREME')
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)


def applyMeuterei2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# player = gc.getPlayer(kTriggeredData.ePlayer)

		iUnitType = gc.getInfoTypeForString('UNIT_QUADRIREME')
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)


def applyMeuterei3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# player = gc.getPlayer(kTriggeredData.ePlayer)

		iUnitType = gc.getInfoTypeForString('UNIT_QUINQUEREME')
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)


def applyMeuterei4(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		# player = gc.getPlayer(kTriggeredData.ePlayer)

		iUnitType = gc.getInfoTypeForString('UNIT_LIBURNE')
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_PIRATE_SEA, DirectionTypes.DIRECTION_SOUTH)

######## KARAWANE ###########


def applyKarawane(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iUnitType = gc.getInfoTypeForString('UNIT_MERCHANT')
		player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_MERCHANT, DirectionTypes.DIRECTION_SOUTH)

		iUnitType = gc.getInfoTypeForString('UNIT_CARAVAN')
		player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_MERCHANT, DirectionTypes.DIRECTION_SOUTH)
		player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_MERCHANT, DirectionTypes.DIRECTION_SOUTH)

######## BALEAREN und KRETA ###########


def canTriggerBalearen(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ONE_CITY_CHALLENGE) and gc.getPlayer(kTriggeredData.ePlayer).isHuman():
				return False

		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		if plot.getOwner() > -1 and plot.getOwner() != gc.getBARBARIAN_PLAYER():
				return False

		return True


def doBalearenRevealed(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		player = gc.getPlayer(kTriggeredData.ePlayer)

		plot.setRevealed(player.getTeam(), True, True, -1)
		# for PAE and the black fog of war
		CvUtil.addScriptData(plot, "H", "X")
		if kTriggeredData.ePlayer == gc.getGame().getActivePlayer():
				CyCamera().JustLookAtPlot(CyMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY))

		return 1


def getHelpBalearen1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]
		iTurns = gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent() / 2

		szHelp = localText.getText("TXT_KEY_EVENT_BALEAREN_HELP_1", (iTurns, ))

		return szHelp


def expireBalearen1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		if gc.getGame().getGameTurn() >= kTriggeredData.iTurn + gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent() / 2:
				return True

		if plot.getOwner() != kTriggeredData.ePlayer and plot.getOwner() != gc.getBARBARIAN_PLAYER() and plot.getOwner() != -1:
				# for PAE and the black fog of war
				CvUtil.removeScriptData(plot, "H")
				return True

		return False


def canTriggerBalearenDone(argsList):
		kTriggeredData = argsList[0]
		trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)
		kOrigTriggeredData = player.getEventOccured(trigger.getPrereqEvent(0))
		plot = gc.getMap().plot(kOrigTriggeredData.iPlotX, kOrigTriggeredData.iPlotY)

		if plot.getOwner() != kTriggeredData.ePlayer:
				return False

		# for PAE and the black fog of war
		CvUtil.removeScriptData(plot, "H")

		return True


def applyKretaDone(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iNumUnits = gc.getMap().getWorldSize() + 1

		iUnitType = gc.getInfoTypeForString('UNIT_ARCHER_KRETA')

		for i in range(iNumUnits):
				player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)


def applyBalearenDone(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iNumUnits = gc.getMap().getWorldSize() + 1

		iUnitType = gc.getInfoTypeForString('UNIT_BALEAREN')

		for i in range(iNumUnits):
				player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)


######## Soeldner ###########

def canTriggerSoeldner(argsList):
		kTriggeredData = argsList[0]
		# trigger = gc.getEventTriggerInfo(kTriggeredData.eTrigger)
		player = gc.getPlayer(kTriggeredData.ePlayer)
		otherPlayer = gc.getPlayer(kTriggeredData.eOtherPlayer)

		if not player.canTradeNetworkWith(kTriggeredData.eOtherPlayer):
				return False

		listResources = []
		listResources.append(gc.getInfoTypeForString('BONUS_CELTIC'))
		listResources.append(gc.getInfoTypeForString('BONUS_ROMAN'))
		listResources.append(gc.getInfoTypeForString('BONUS_NUMID'))
		listResources.append(gc.getInfoTypeForString('BONUS_NUBIA'))
		listResources.append(gc.getInfoTypeForString('BONUS_GREEK'))
		listResources.append(gc.getInfoTypeForString('BONUS_PERSIA'))
		listResources.append(gc.getInfoTypeForString('BONUS_GERMAN'))
		listResources.append(gc.getInfoTypeForString('BONUS_INDIA'))

		bFound = False
		for iResource in listResources:
				if player.getNumTradeableBonuses(iResource) > 1 and otherPlayer.getNumAvailableBonuses(iResource) <= 0:
						bFound = True
						break

		if not bFound:
				return False

		for iTeam in range(gc.getMAX_CIV_TEAMS()):
				if iTeam != player.getTeam() and iTeam != otherPlayer.getTeam() and gc.getTeam(iTeam).isAlive():
						if gc.getTeam(iTeam).isAtWar(otherPlayer.getTeam()) and not gc.getTeam(iTeam).isAtWar(player.getTeam()):
								return True

		return False


######## THORGAL ###########

def applyThorgal(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		iUnitType = gc.getInfoTypeForString('UNIT_VIKING_2')
		NewUnit = player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
		NewUnit.setName("Thorgal")

def getHelpThorgal(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]
		szHelp = localText.getText("TXT_KEY_EVENT_THORGAL_HELP", (gc.getUnitInfo(gc.getInfoTypeForString("UNIT_VIKING_2")).getTextKey(), ))
		return szHelp


######## HERESY ###########
# PAE: Ketzerei tolerieren, die Glaeubigen eine Zeit lang mit gesenkten Steuern belohnen:
# +1 Zufriedenheit (TEMP_HAPPY) in allen eigenen Staedten mit der Staatsreligion, 10 Runden (Spieltempo)
def getHelpHeresy2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		iTurns = 4 * gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent() / 100
		szHelp = localText.getText("TXT_KEY_EVENT_HERESY_2_HELP", (gc.getReligionInfo(kTriggeredData.eReligion).getTextKey(), iTurns))
		return szHelp

def applyHeresy2(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		iTurns = 4 * gc.getGameSpeedInfo(gc.getGame().getGameSpeedType()).getGrowthPercent() / 100
		for loopCity in CvUtil.getCities(gc.getPlayer(kTriggeredData.ePlayer)):
			if loopCity.isHasReligion(kTriggeredData.eReligion):
				loopCity.changeHappinessTimer(iTurns)


######## BEDUINEN ###########

def canTriggerBeduinen(argsList):
		kTriggeredData = argsList[0]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		# If Barbarians are disabled in this game, this event will not occur.
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
				return False

		#   At least one civ on the board must know Sattel.
		bFoundValid = False
		iTech = gc.getInfoTypeForString('TECH_HORSEBACK_RIDING_2')
		for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
				loopPlayer = gc.getPlayer(iPlayer)
				if loopPlayer.isAlive():
						if gc.getTeam(loopPlayer.getTeam()).isHasTech(iTech):
								bFoundValid = True
								break

		if not bFoundValid:
				return False

		#  Find an eligible plot
		map = gc.getMap()
		terr_desert = gc.getInfoTypeForString('TERRAIN_DESERT')
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.getTerrainType() == terr_desert and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						return True

		return False

def getHelpBeduinen1(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_BEDUINEN_HELP_1", ())

		return szHelp

def applyBeduinen1(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]
		# player = gc.getPlayer(kTriggeredData.ePlayer)

		listPlots = []
		map = gc.getMap()
		terr_desert = gc.getInfoTypeForString('TERRAIN_DESERT')
		for i in range(map.numPlots()):
				plot = map.plotByIndex(i)
				if plot.getOwner() == -1 and not plot.isWater() and not plot.isImpassable() and plot.getTerrainType() == terr_desert and plot.area().getCitiesPerPlayer(kTriggeredData.ePlayer) > 0 and plot.isAdjacentPlayer(kTriggeredData.ePlayer, True):
						listPlots.append(i)

		if not listPlots:
				return

		plot = map.plotByIndex(listPlots[gc.getGame().getSorenRandNum(len(listPlots), "Beduinen event location")])

		iNumUnits = map.getWorldSize() + 2

		iUnitType = gc.getInfoTypeForString('UNIT_BEDUINE')

		barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		for i in range(iNumUnits):
				barbPlayer.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK_CITY_LEMMING, DirectionTypes.DIRECTION_SOUTH)


# Check City colony or province after events
# Nicht wieder entfernen!!! Das braucht man in den Events!
def doCheckCityStatus(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		pCity = player.getCity(kTriggeredData.iCityId)

		PAE_City.doCheckCityState(pCity)


######## BIER ###########
# -- by Thorgal --
def canTriggerBier(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())
		if team.isHasTech(gc.getInfoTypeForString("TECH_GAERUNG")):
				return False

		return True


def applyBier(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		iTeam = player.getTeam()
		pTeam = gc.getTeam(iTeam)

		pTeam.setHasTech(gc.getInfoTypeForString("TECH_GAERUNG"), 1, kTriggeredData.ePlayer, 0, 1)


######## KAMEL DOMESTIZIERUNG ###########
# -- requested by JohnDay; event idea by Flunky --
def canTriggerKamel(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())
		if team.isHasTech(gc.getInfoTypeForString("TECH_KAMELZUCHT")):
				return False

		return True


def applyKamel(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		iTeam = player.getTeam()
		pTeam = gc.getTeam(iTeam)

		pTeam.setHasTech(gc.getInfoTypeForString("TECH_KAMELZUCHT"), 1, kTriggeredData.ePlayer, 0, 1)


#######  Waldbrand ########
def setForestFire(argsList):
		kTriggeredData = argsList[0]
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		iForestFire = gc.getInfoTypeForString("FEATURE_FOREST_FIRE")
		plot.setFeatureType(iForestFire, 1)
		# PAE 7.19.2: Meldung an den Besitzer
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		if pPlayer.isHuman():
				pCity = pPlayer.getCity(kTriggeredData.iCityId)
				if not pCity.isNone():
						CyInterface().addMessage(kTriggeredData.ePlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_FOREST_FIRE_START", (pCity.getName(),)),
																		 "AS2D_FEATURE_FOREST_FIRE", 2, gc.getFeatureInfo(iForestFire).getButton(), ColorTypes(7), plot.getX(), plot.getY(), True, True)

def applyForest1(argsList):
		kTriggeredData = argsList[1]
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		plot.setFeatureType(gc.getInfoTypeForString("FEATURE_FOREST_NEW"), 1)

def applyForest2(argsList):
		kTriggeredData = argsList[1]
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		plot.setFeatureType(gc.getInfoTypeForString("FEATURE_FOREST_BURNT"), 1)


# Mining Accident / earthquake next to a city
def setCityRuins(argsList):
		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)
		city = player.getCity(kTriggeredData.iCityId)
		city.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CITY_RUINS"), 1)


###### Reflexbogen #######
def canTriggerReflex(argsList):
		kTriggeredData = argsList[0]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		team = gc.getTeam(player.getTeam())
		if team.isHasTech(gc.getInfoTypeForString("TECH_REFLEXBOGEN")):
				return False

		return True

def applyReflex(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		iTeam = player.getTeam()
		pTeam = gc.getTeam(iTeam)

		pTeam.setHasTech(gc.getInfoTypeForString("TECH_REFLEXBOGEN"), 1, kTriggeredData.ePlayer, 0, 1)


######## Rome_Religion_3 ###########
def applyRome_Religion_3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iUnitType = gc.getInfoTypeForString('UNIT_PROPHET')
		NewUnit = player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)

		NewUnit.setName("Pontifex Maximus")


def getHelpEvent_Prophet(argsList):
		# iEvent = argsList[0]
		# kTriggeredData = argsList[1]

		szHelp = localText.getText("TXT_KEY_EVENT_PROPHET", ())

		return szHelp

######## Zoro_3 ###########


def applyZoro_3(argsList):
		# iEvent = argsList[0]
		kTriggeredData = argsList[1]

		player = gc.getPlayer(kTriggeredData.ePlayer)
		plot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)

		iUnitType = gc.getInfoTypeForString('UNIT_PROPHET')
		NewUnit = player.initUnit(iUnitType, plot.getX(), plot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)

		NewUnit.setName("Zarathustra")

######## KEIN_WEIN ###########


def canTriggerKeinWein(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_WINE')) > 0:
				return False

		return True

######## KEINE_OLIVEN ###########


def canTriggerKeineOliven(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_OLIVES')) > 0:
				return False

		return True

######## KEINE_BRONZE ###########


def canTriggerBlei(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_COPPER')) > 0:
				if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_COAL')) == 0 and \
								player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_ZINN')) == 0:
						return True

		return False


def canTriggerKupfer(argsList):

		kTriggeredData = argsList[0]
		player = gc.getPlayer(kTriggeredData.ePlayer)

		if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_COPPER')) == 0:
				if player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_COAL')) > 0 or \
								player.getNumAvailableBonuses(gc.getInfoTypeForString('BONUS_ZINN')) > 0:
						return True

		return False

#############################

def canTriggerNoWar(argsList):
		kTriggeredData = argsList[0]
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		pTeam = gc.getTeam(pPlayer.getTeam())
		if pPlayer.getStateReligion() not in L.LMonoReligions:
				if pPlayer.getCurrentEra() > 0:
						if not pTeam.getAtWarCount(True):
								return True
		return False

def canDoNO_WAR_1(argsList):
		kTriggeredData = argsList[1]
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		pPlot = gc.getMap().plot(kTriggeredData.iPlotX, kTriggeredData.iPlotY)
		for iUnit in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(iUnit)
				if pLoopUnit.getOwner() == kTriggeredData.ePlayer and pLoopUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SLAVE"):
						return True
		return False

def canDoNO_WAR_2(argsList):
		kTriggeredData = argsList[1]
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		pCity = pPlayer.getCity(kTriggeredData.iCityId)
		# 7.19.2: nur Braustaette oder Taverne
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_BRAUSTAETTE")):
				return True
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_TAVERN")):
				return True
		return False

def doNO_WAR_Building(argsList):
		kTriggeredData = argsList[1]
		pPlayer = gc.getPlayer(kTriggeredData.ePlayer)
		pCity = pPlayer.getCity(kTriggeredData.iCityId)
		if pCity.isProductionBuilding():
				iChange = int(pCity.getProduction() / 2)
				pCity.changeProduction(-iChange)

def getHelpNoWarSlave(argsList):
		return localText.getText("TXT_KEY_EVENT_NO_WAR_HELP1", ())

def getHelpNoWarTavern(argsList):
		return localText.getText("TXT_KEY_EVENT_NO_WAR_HELP2", ())

def getHelpNoWarBuilding(argsList):
		return localText.getText("TXT_KEY_EVENT_NO_WAR_HELP3", ())


#############################

def canTriggerBordell(argsList):
		pPlayer = gc.getPlayer(argsList[1])
		iCity = argsList[2]
		pCity = pPlayer.getCity(iCity)
		iBuilding = gc.getInfoTypeForString("BUILDING_BORDELL")
		#if pCity.getNumRealBuilding(iBuilding): return False
		if pCity.isHasBuilding(iBuilding):
			return False
		# Tech Check muss sein, weil dieses Event direkt im EventManager ausgeführt wird und es sonst immer startet
		if not gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_SYNKRETISMUS")):
			return False
		# 1:4 chance
		if gc.getGame().getSorenRandNum(4, "Event:canTriggerBordell") != 0:
			return False
		# check Order Queue in dieser Stadt
		for iOrderCurrentCity in range(pCity.getOrderQueueLength()):
				pOrder = pCity.getOrderFromQueue(iOrderCurrentCity)
				if pOrder.eOrderType == OrderTypes.ORDER_CONSTRUCT and pOrder.iData1 == iBuilding:
						return False
		return True


