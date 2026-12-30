# Imports
import os
from CvPythonExtensions import (CyGlobalContext, CyInterface, CyGame,
											CyTranslator, CyMap, DirectionTypes,
											ColorTypes, UnitAITypes, CyPopupInfo,
											ButtonPopupTypes, plotDirection, UnitTypes,
											CyAudioGame, plotDistance, plotXY,
											isWorldWonderClass, isTeamWonderClass,
											isNationalWonderClass, InterfaceMessageTypes,
											CommerceTypes, YieldTypes, FontSymbols,
											PlayerOptionTypes, GameOptionTypes, ActivityTypes,
											DomainTypes)
# import CvEventInterface
import CvUtil

import PAE_Sklaven
import PAE_Unit
import PAE_Barbaren
import PAE_Christen
import PAE_Mercenaries
import PAE_Lists as L

# Defines
gc = CyGlobalContext()
PAEMod = "Pie'sAncientEurope"

# PAE Stadtstatus
iPopDorf = 3
iPopStadt = 6
iPopProvinz = 12
iPopMetropole = 20


# PAE 7.24 Texte mit Bischof statt Statthalter
LBishopTexts = (
		"TXT_KEY_BUTTON_CONTACT_STATTHALTER",
		"TXT_KEY_POPUP_STATTHALTER_HALTUNG",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_2",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_3_2",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_3_3",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_3_7",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_0",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_1",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_2",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_3",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_4",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_5",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_6",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_7",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_8",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_9",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_10",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_REACTION_POS",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_6",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_8",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN",
		"TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN2",
		"TXT_KEY_POPUP_STATTHALTER_3",
		"TXT_KEY_POPUP_STATTHALTER_4",
)


def getGovernorTextKey(pCity, sKey):
		"""Mit Bischofssitz oder Dioecesis spricht der Bischof statt des Statthalters"""
		if sKey in LBishopTexts:
				for sBuilding in ("BUILDING_BISCHOFSSITZ", "BUILDING_DIOECESIS"):
						iBuilding = gc.getInfoTypeForString(sBuilding)
						if iBuilding != -1 and pCity.isHasBuilding(iBuilding):
								return sKey + "_BISCHOF"
		return sKey


def onModNetMessage(argsList):
		iData0, iData1, iData2, iData3, iData4 = argsList
		iData5 = iData4
		iData4 = iData3
		iData3 = iData2
		iData2 = iData1
		iData1 = iData0

		# Provinzhauptstadt Statthalter Tribut
		if iData1 == 678:
				# iData2 = iPlayer, iData3 = CityID, iData4 = Antwort [0,1,2] , iData5 = Tribut
				pPlayer = gc.getPlayer(iData2)
				pCity = pPlayer.getCity(iData3)
				iTribut = iData5
				iTribut2 = iData5 / 2

				iGold = pPlayer.getGold()
				bDoRebellion = False
				iAddHappiness = -2
				bPaid = False
				bDouble = False
				iRandRebellion = CvUtil.myRandom(100, "iRandRebellion")

				if iGold >= iTribut:
						if iData4 == 0:
								pPlayer.changeGold(-iTribut)
								iAddHappiness = 1
								bPaid = True
								bDouble = True
						elif iData4 == 1:
								pPlayer.changeGold(-iTribut2)
								iAddHappiness = 0
								bPaid = True

				elif iGold >= iTribut2:
						if iData4 == 0:
								pPlayer.changeGold(-iTribut2)
								iAddHappiness = 0
								bPaid = True

				elif iGold > 0:
						if iData4 == 0:
								pPlayer.setGold(0)
								iAddHappiness = 0

				# Happiness setzen (Bug bei CIV, Man muss immer den aktuellen Wert + die Aenderung setzen)
				iBuildingClass = gc.getInfoTypeForString("BUILDINGCLASS_PROVINZPALAST")
				iBuildingHappiness = pCity.getBuildingHappyChange(iBuildingClass) + iAddHappiness
				pCity.setBuildingHappyChange(iBuildingClass, iBuildingHappiness)

				# Chance einer Rebellion: Unhappy Faces * Capital Distance
				iCityHappiness = pCity.happyLevel() - pCity.unhappyLevel(0)
				if iCityHappiness < 0:
						# Abstand zur Hauptstadt
						if not pPlayer.getCapitalCity().isNone() and pPlayer.getCapitalCity() is not None:
								iDistance = plotDistance(pPlayer.getCapitalCity().getX(), pPlayer.getCapitalCity().getY(), pCity.getX(), pCity.getY())
						else:
								iDistance = 20
						iChance = iCityHappiness * (-1) * iDistance
						if iChance > iRandRebellion:
								bDoRebellion = True

				if bDoRebellion:
						CyInterface().addMessage(iData2, True, 10, CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_REACTION_NEG",
														(pCity.getName(),)), "AS2D_REVOLTSTART", 2, None, ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						# Dies soll doppelte Popups in PB-Spielen vermeiden.
						if iData2 == gc.getGame().getActivePlayer():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_REACTION_NEG", (pCity.getName(), )))
								popupInfo.addPopup(iData2)
						doProvinceRebellion(pCity)
				elif bPaid:
						CyInterface().addMessage(iData2, True, 10, CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_REACTION_POS"),
														(pCity.getName(),)), "AS2D_BUILD_BANK", 2, None, ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
						szBuffer = CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN"), (pCity.getName(), ))
						iRand = 1 + CvUtil.myRandom(23, "provinz_thx")
						szBuffer = szBuffer + CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_"+str(iRand)), ())

						# 1 Unit as gift:
						lGift = []
						# Auxiliar
						iAuxiliar = gc.getCivilizationInfo(gc.getPlayer(pCity.getOriginalOwner()).getCivilizationType()).getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AUXILIAR"))
						if iAuxiliar == -1:
								iAuxiliar = gc.getInfoTypeForString("UNIT_AUXILIAR")
						if pCity.canTrain(iAuxiliar, 0, 0):
								lGift.append(iAuxiliar)
						if pCity.canTrain(gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE"), 0, 0):
								lGift.append(gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE"))
						# Food
						# lGift.append(gc.getInfoTypeForString("UNIT_SUPPLY_FOOD"))
						# Slave
						# if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")):
						lGift.append(gc.getInfoTypeForString("UNIT_SLAVE"))
						# Mounted
						if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STABLE")):
								lGift.append(gc.getInfoTypeForString("UNIT_HORSE"))

								lMounted = [
										gc.getInfoTypeForString("UNIT_CHARIOT"),
										gc.getInfoTypeForString("UNIT_HORSE_ARCHER"),
										gc.getInfoTypeForString("UNIT_HEAVY_HORSEMAN")
								]
								for iUnit in lMounted:
										if pCity.canTrain(iUnit, 0, 0):
												lGift.append(iUnit)

						# Elefant
						if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE")):
								lGift.append(gc.getInfoTypeForString("UNIT_ELEFANT"))
								if pCity.canTrain(gc.getInfoTypeForString("UNIT_WAR_ELEPHANT"), 0, 0):
										lGift.append(gc.getInfoTypeForString("UNIT_WAR_ELEPHANT"))
						# Kamel
						if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CAMEL_STABLE")):
								# lGift.append(gc.getInfoTypeForString("UNIT_CARAVAN"))
								if pCity.canTrain(gc.getInfoTypeForString("UNIT_ARABIA_CAMELARCHER"), 0, 0):
										lGift.append(gc.getInfoTypeForString("UNIT_ARABIA_CAMELARCHER"))
								if pCity.canTrain(gc.getInfoTypeForString("UNIT_CAMEL_CATAPHRACT"), 0, 0):
										lGift.append(gc.getInfoTypeForString("UNIT_CAMEL_CATAPHRACT"))

						# Choose unit
						iRand = CvUtil.myRandom(len(lGift), "unitgift")

						# Dies soll doppelte Popups in PB-Spielen vermeiden.
						if iData2 == gc.getGame().getActivePlayer():
								# Auxiliars as gift:
								#iAnz = 1 + CvUtil.myRandom(3, "Auxiliars as gift")
								#if iAnz == 1: szBuffer = szBuffer + CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN2_SINGULAR",("", ))
								# else: szBuffer = szBuffer + CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN2_PLURAL",(iAnz, ))
								szBuffer = szBuffer + CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_THX_MAIN2"), (gc.getUnitInfo(lGift[iRand]).getDescriptionForm(0),))
								if bDouble:
										szBuffer = szBuffer + u" (2x)"

								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(szBuffer)
								popupInfo.addPopup(iData2)

						pPlayer.initUnit(lGift[iRand], pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
						if bDouble:
								pPlayer.initUnit(lGift[iRand], pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)

		# Statthalter / Tribut
		if iData1 == 737:
				# iData1, iData2, ... , iData5
				# First:  737, iCityID, iPlayer, -1, -1
				# Second: 737, iCityID, iPlayer, iButtonID (Typ), -1
				# Third:  737, iCityID, iPlayer, iTyp, iButtonID
				pPlayer = gc.getPlayer(iData3)
				pCity = pPlayer.getCity(iData2)
				pPlot = pCity.plot()

				if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
						return

				if iData4 == -1:
						# Dies soll doppelte Popups in PB-Spielen vermeiden.
						if iData3 == gc.getGame().getActivePlayer():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_0", (pCity.getName(),)))
								popupInfo.setData1(iData2)  # CityID
								popupInfo.setData2(iData3)  # iPlayer
								popupInfo.setData3(-1)  # iTyp (Einfluss oder Tribut)
								popupInfo.setOnClickedPythonCallback("popupStatthalterTribut")

								# Button 0: Einfluss verbessern
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_1", ()), "Art/Interface/Buttons/Actions/button_statthalter_einfluss.dds")
								# Button 1: Tribut fordern
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_2", ()),
																	",Art/Interface/Buttons/Civics/Decentralization.dds,Art/Interface/Buttons/Civics_Civilizations_Religions_Atlas.dds,4,1")
								# Button 2: Statthalter entfernen
								popupInfo.addPythonButton(CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_STATTHALTER_3"), ()), "Art/Interface/Buttons/Buildings/button_city_provinz.dds")
								# Button 3: PAE 7.24 Versorger bereitstellen, grau wenn zu wenig Nahrung im Lager ist
								if canGovernorWagon(pCity, False):
										iUnit = gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")
										szText = CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_WAGON", (gc.getUnitInfo(iUnit).getDescriptionForm(0), pCity.getFood() / 2, PAE_Unit.getUnitSupplyFood()))
										if not canGovernorWagon(pCity):
												szText = CyTranslator().changeTextColor(szText, gc.getInfoTypeForString("COLOR_GREY"))
										popupInfo.addPythonButton(szText, gc.getUnitInfo(iUnit).getButton())

								# Cancel button
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
								popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
								popupInfo.addPopup(iData3)

				# PAE 7.24 einmal pro Runde, Sperre an der Stadt statt am Feld, auch fuer noch offene Popups
				elif iData4 in (0, 1) and CvUtil.getScriptData(pCity, ["tribut"], 0) != 0:
						return

				# -- Einfluss verbessern --
				elif iData4 == 0:

						# iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
						iBuildingHappiness = pCity.getExtraHappiness()
						# Button 0: kleine Spende
						iGold1 = pCity.getPopulation() * 4
						iHappy1 = 1
						# Button 1: grosse Spende
						iGold2 = pCity.getPopulation() * 8
						iHappy2 = 2

						# Gold-Check
						if iData5 == 0 and pPlayer.getGold() < iGold1:
								iData5 = -1
						if iData5 == 1 and pPlayer.getGold() < iGold2:
								iData5 = -1

						if iData5 == -1:
								# Dies soll doppelte Popups in PB-Spielen vermeiden.
								if iData3 == gc.getGame().getActivePlayer():
										szText = CyTranslator().getText("[H2]", ())\
												+ CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_1", ()).upper()\
												+ CyTranslator().getText(r"[\H2][NEWLINE]", ())
										szText += CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_STATTHALTER_HALTUNG"), ())
										szText += u": %d " % (abs(iBuildingHappiness))
										if iBuildingHappiness < 0:
												szText += CyTranslator().getText("[ICON_UNHAPPY]", ())
										else:
												szText += CyTranslator().getText("[ICON_HAPPY]", ())

										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
										popupInfo.setText(szText)
										popupInfo.setData1(iData2)  # CityID
										popupInfo.setData2(iData3)  # iPlayer
										popupInfo.setData3(iData4)  # iTyp (Einfluss oder Tribut)
										popupInfo.setOnClickedPythonCallback("popupStatthalterTribut")

										# Button 0: kleine Spende
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_GOLD1", (iGold1, iHappy1)), "Art/Interface/Buttons/Actions/button_statthalter_gold1.dds")
										# Button 1: grosse Spende
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_GOLD2", (iGold2, iHappy2)), "Art/Interface/Buttons/Actions/button_statthalter_gold2.dds")

										# Cancel button
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
										popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
										popupInfo.addPopup(iData3)

						# Triumphzug
						elif iData5 == 0:
								pCity.changeExtraHappiness(iHappy1)
								pPlayer.changeGold(-iGold1)
								iImmo = 2

						# Mehrtaegiges Fest
						elif iData5 == 1:
								pCity.changeExtraHappiness(iHappy2)
								pPlayer.changeGold(-iGold2)
								iImmo = 3

						if iData5 == 0 or iData5 == 1:
								if iData3 == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound("AS2D_COINS")
										CyAudioGame().Play2DSound("AS2D_WELOVEKING")

								# Einheiten sind nun beschaeftigt
								iNumUnits = pPlot.getNumUnits()
								if iNumUnits > 0:
										for k in range(iNumUnits):
												if iData3 == pPlot.getUnit(k).getOwner():
														pPlot.getUnit(k).setImmobileTimer(iImmo)

								# Do this only once per turn
								CvUtil.addScriptData(pCity, "tribut", 1)


				# -- Tribut fordern --
				elif iData4 == 1:

						# iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
						iBuildingHappiness = pCity.getExtraHappiness()
						iUnit1 = gc.getInfoTypeForString("UNIT_GOLDKARREN")
						iUnhappy1 = 2
						iUnit2 = gc.getCivilizationInfo(gc.getPlayer(pCity.getOriginalOwner()).getCivilizationType()).getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AUXILIAR"))
						if iUnit2 == -1:
								iUnit2 = gc.getInfoTypeForString("UNIT_AUXILIAR")
						iUnhappy2 = 1
						iUnit3 = gc.getInfoTypeForString("UNIT_SUPPLY_FOOD")
						iUnhappy3 = 1
						iUnit4 = gc.getInfoTypeForString("UNIT_SLAVE")
						iUnhappy4 = 1

						if iData5 == -1:
								# Dies soll doppelte Popups in PB-Spielen vermeiden.
								if iData3 == gc.getGame().getActivePlayer():
										szText = CyTranslator().getText("[H2]", ())\
												+ CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_2", ()).upper()\
												+ CyTranslator().getText(r"[\H2][NEWLINE]", ())
										szText += CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_STATTHALTER_HALTUNG"), ())
										szText += u": %d " % (abs(iBuildingHappiness))
										if iBuildingHappiness < 0:
												szText += CyTranslator().getText("[ICON_UNHAPPY]", ())
										else:
												szText += CyTranslator().getText("[ICON_HAPPY]", ())

										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
										popupInfo.setText(szText)
										popupInfo.setData1(iData2)  # CityID
										popupInfo.setData2(iData3)  # iPlayer
										popupInfo.setData3(iData4)  # iTyp (Einfluss oder Tribut)
										popupInfo.setOnClickedPythonCallback("popupStatthalterTribut")

										# Button 0: Goldkarren
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_TRIBUT1",
													(gc.getUnitInfo(iUnit1).getDescriptionForm(0), iUnhappy1)), gc.getUnitInfo(iUnit1).getButton())
										# Button 1: Hilfstrupp
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_TRIBUT2",
													(gc.getUnitInfo(iUnit2).getDescriptionForm(0), iUnhappy2)), gc.getUnitInfo(iUnit2).getButton())
										# Button 2: Getreidekarren
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_TRIBUT3",
													(gc.getUnitInfo(iUnit3).getDescriptionForm(0), iUnhappy3)), gc.getUnitInfo(iUnit3).getButton())
										# Button 3: Sklave
										if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")):
												popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_TRIBUT4",
															(gc.getUnitInfo(iUnit4).getDescriptionForm(0), iUnhappy4)), gc.getUnitInfo(iUnit4).getButton())

										# Cancel button
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
										popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
										popupInfo.addPopup(iData3)

						# Goldkarren
						elif iData5 == 0:
								# pCity.setBuildingHappyChange geht nicht, weil die Stadt auch Negatives positiv anrechnet
								pCity.changeExtraHappiness(-iUnhappy1)
								NewUnit = pPlayer.initUnit(iUnit1, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
								NewUnit.setImmobileTimer(1)
						# Hilfstrupp
						elif iData5 == 1:
								pCity.changeExtraHappiness(-iUnhappy2)
								NewUnit = pPlayer.initUnit(iUnit2, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
								iRand = 1 + CvUtil.myRandom(3, "aux_promo")
								if iRand >= 1:
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT1"), True)
								if iRand >= 2:
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT2"), True)
								if iRand >= 3:
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT3"), True)
								NewUnit.setImmobileTimer(1)
						# Getreide
						elif iData5 == 2:
								pCity.changeExtraHappiness(-iUnhappy3)
								NewUnit = pPlayer.initUnit(iUnit3, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
								NewUnit.setImmobileTimer(1)
						# Sklaven
						elif iData5 == 3:
								pCity.changeExtraHappiness(-iUnhappy4)
								NewUnit = pPlayer.initUnit(iUnit4, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
								NewUnit.setImmobileTimer(1)

						if iData5 > -1:
								if iData3 == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound("AS2D_UNIT_BUILD_UNIT")

								# Do this only once per turn
								CvUtil.addScriptData(pCity, "tribut", 1)

				# -- Provinzstatthalter aus der Stadt entfernen --
				elif iData4 == 2:

						if iData5 == -1:
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_STATTHALTER_4"), (pCity.getName(),)))
								popupInfo.setData1(iData2)  # CityID
								popupInfo.setData2(iData3)  # iPlayer
								popupInfo.setData3(iData4)  # iTyp (Einfluss oder Tribut)
								popupInfo.setOnClickedPythonCallback("popupStatthalterTribut")

								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_YES2", ()), "Art/Interface/Buttons/General/CheckMark.dds")
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_NO2", ()), "Art/Interface/Buttons/Actions/Cancel.dds")

								popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
								popupInfo.addPopup(iData3)

						elif iData5 == 0:
								pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST"), 0)
								if iData3 == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound("AS2D_SS_CITY_ANCIENT_LARGE_BED")

				# -- PAE 7.24 Versorger bereitstellen, kostet den halben Nahrungsvorrat --
				elif iData4 == 3:

						# einmal pro Runde, wird in onCityDoTurn zurueckgesetzt
						if CvUtil.getScriptData(pCity, ["tribut"], 0) == 0 and canGovernorWagon(pCity):
								doGovernorWagon(pCity)
								CvUtil.addScriptData(pCity, "tribut", 1)
								if iData3 == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound("AS2D_UNIT_BUILD_UNIT")

		# Statthalter: sell buildings
		if iData1 == 770:
				# iData1, iData2, ... , iData5
				# First:  770, iCityID, iPlayer, -1, -1
				# Second: 770, iCityID, iPlayer, iButton, -1
				# Third:  770, iCityID, iPlayer, iBuilding, iButton
				pPlayer = gc.getPlayer(iData3)
				pCity = pPlayer.getCity(iData2)

				# Dies soll doppelte Popups in PB-Spielen vermeiden.
				# nur die Popups (iData5 == -1) beim Spieler selbst, der Verkauf laeuft auf allen Rechnern
				if iData5 == -1 and iData3 != gc.getGame().getActivePlayer(): return

				# Choose Building
				if iData4 == -1 and iData5 == -1:
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
						popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_1", (pCity.getName(),)))
						popupInfo.setData1(iData2)  # CityID
						popupInfo.setData2(iData3)  # iPlayer
						popupInfo.setData3(-1)
						popupInfo.setOnClickedPythonCallback("popupStatthalterSellBuilding")

						# Button 0: Cancel button
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")

						iRange = gc.getNumBuildingInfos()
						for iBuilding in range(iRange):
							if pCity.getNumRealBuilding(iBuilding) > 0:
								BuildingInfo = gc.getBuildingInfo(iBuilding)
								if (	BuildingInfo.getProductionCost() > 0 and 
										not isWorldWonderClass(BuildingInfo.getBuildingClassType()) and
										(	BuildingInfo.getMaintenanceModifier() > 0 or 
											pCity.getBuildingHappiness(iBuilding) < 0 or
											pCity.getBuildingHealth(iBuilding) < 0
										)
									):
									szText = BuildingInfo.getDescription()

									i = iBuilding
									szRightBuffer = u": "
									bFirst = True

									# Religion
									if BuildingInfo.getPrereqReligion() != -1:
										bFirst = False
										szRightBuffer += u"%c" % gc.getReligionInfo(BuildingInfo.getPrereqReligion()).getChar()

									# Bonus der Buildings
									if pCity.getNumActiveBuilding(i) > 0:

											# Trade
											iValue = BuildingInfo.getTradeRoutes()
											if iValue > 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													szTempBuffer = u"+%d%c" % (iValue, CyGame().getSymbolID(FontSymbols.TRADE_CHAR))
													szRightBuffer = szRightBuffer + szTempBuffer
											# Trade modifier in %
											iValue = BuildingInfo.getTradeRouteModifier()
											if iValue > 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													szTempBuffer = u"+%d%s%c" % (iValue, "%", CyGame().getSymbolID(FontSymbols.TRADE_CHAR))
													szRightBuffer = szRightBuffer + szTempBuffer

											# XP
											iValue = BuildingInfo.getFreeExperience()
											if iValue > 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													szTempBuffer = u"+%d%s" % (iValue, "XP")
													szRightBuffer = szRightBuffer + szTempBuffer

											# Gesundheit
											iHealth = pCity.getBuildingHealth(i)
											if iHealth != 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													if iHealth > 0:
															szTempBuffer = u"+%d%c" % (iHealth, CyGame().getSymbolID(FontSymbols.HEALTHY_CHAR))
													else:
															szTempBuffer = u"+%d%c" % (-(iHealth), CyGame().getSymbolID(FontSymbols.UNHEALTHY_CHAR))
													szRightBuffer = szRightBuffer + szTempBuffer

											# Zufriedenheit
											iHappiness = pCity.getBuildingHappiness(i)
											if iHappiness != 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													if iHappiness > 0:
															szTempBuffer = u"+%d%c" % (iHappiness, CyGame().getSymbolID(FontSymbols.HAPPY_CHAR))
													else:
															szTempBuffer = u"+%d%c" % (-(iHappiness), CyGame().getSymbolID(FontSymbols.UNHAPPY_CHAR))
													szRightBuffer = szRightBuffer + szTempBuffer

											# Yieldbonus (Food, Prod, Commerce)
											for j in range(YieldTypes.NUM_YIELD_TYPES):
													# Fixwerte
													iYield = BuildingInfo.getYieldChange(j) + pCity.getNumBuilding(i) * \
															pCity.getBuildingYieldChange(BuildingInfo.getBuildingClassType(), j)
													if iYield != 0:
															if not bFirst: szRightBuffer = szRightBuffer + ", "
															else: bFirst = False
															if iYield > 0:
																	szTempBuffer = u"+%d%c" % (iYield, gc.getYieldInfo(j).getChar())
															else:
																	szTempBuffer = u"%d%c" % (iYield, gc.getYieldInfo(j).getChar())
															szRightBuffer = szRightBuffer + szTempBuffer

													# Prozent
													iYield = BuildingInfo.getYieldModifier(j)
													if iYield != 0:
															if not bFirst: szRightBuffer = szRightBuffer + ", "
															else: bFirst = False
															if iYield > 0:
																	szTempBuffer = u"+%d%s%c" % (iYield, "%", gc.getYieldInfo(j).getChar())
															else:
																	szTempBuffer = u"%d%s%c" % (iYield, "%", gc.getYieldInfo(j).getChar())
															szRightBuffer = szRightBuffer + szTempBuffer

											# Defense/Defence
											iValue = BuildingInfo.getDefenseModifier()
											if iValue > 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													szTempBuffer = u"+%d%%%c" % (iValue, CyGame().getSymbolID(FontSymbols.DEFENSE_CHAR))
													szRightBuffer = szRightBuffer + szTempBuffer


									# betrifft hier auch obsolete Buildings
									# Commercebonus (Gold, Wissen, Kultur, Spionage)
									for j in range(CommerceTypes.NUM_COMMERCE_TYPES):

											# Fixwerte
											iCommerce = pCity.getBuildingCommerceByBuilding(j, i) / pCity.getNumBuilding(i)
											if iCommerce != 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													if iCommerce > 0:
															szTempBuffer = u"+%d%c" % (iCommerce, gc.getCommerceInfo(j).getChar())
													else:
															szTempBuffer = u"%d%c" % (iCommerce, gc.getCommerceInfo(j).getChar())
													szRightBuffer = szRightBuffer + szTempBuffer

											# in Prozent
											iCommerce = BuildingInfo.getCommerceModifier(j)
											if iCommerce != 0:
													if not bFirst: szRightBuffer = szRightBuffer + ", "
													else: bFirst = False
													if iCommerce > 0:
															szTempBuffer = u"+%d%s%c" % (iCommerce, "%", gc.getCommerceInfo(j).getChar())
													else:
															szTempBuffer = u"%d%s%c" % (iCommerce, "%", gc.getCommerceInfo(j).getChar())
													szRightBuffer = szRightBuffer + szTempBuffer

									#if BuildingInfo.getHappiness() > 0:
									#	szRightBuffer += u" +%d" % BuildingInfo.getHappiness() + CyTranslator().getText("[ICON_HAPPY]", ("", ))
									#if BuildingInfo.getHappiness() < 0:
									#	szRightBuffer += u" %d" % BuildingInfo.getHappiness() + CyTranslator().getText("[ICON_UNHAPPY]", ("", ))
									# Maintenance
									if BuildingInfo.getMaintenanceModifier() > 0:
										if not bFirst: szRightBuffer = szRightBuffer + ", "
										else: bFirst = False
										iBuildingMaintenance = BuildingInfo.getMaintenanceModifier()
										szRightBuffer += u"<color=230,40,20>%d%% " % iBuildingMaintenance
										szRightBuffer +=	CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_UPKEEP2", ())
										iMaintenance = 1.0 * pCity.getMaintenance() / (100 + pCity.getMaintenanceModifier()) * iBuildingMaintenance
										szRightBuffer += u" (%.2f%c)</color>" % (iMaintenance, gc.getCommerceInfo(0).getChar())

									popupInfo.addPythonButton(szText + szRightBuffer, BuildingInfo.getButton())

						# Cancel button
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")
						popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
						popupInfo.addPopup(iData3)

				elif iData5 == -1:
						iBuildingButton = 0 # erster Button ist CANCEL(!)
						iRange = gc.getNumBuildingInfos()
						for iBuilding in range(iRange):
							if pCity.isHasBuilding(iBuilding):
								BuildingInfo = gc.getBuildingInfo(iBuilding)
								if (	BuildingInfo.getProductionCost() > 0 and 
										not isWorldWonderClass(BuildingInfo.getBuildingClassType()) and
										(	BuildingInfo.getMaintenanceModifier() > 0 or 
											pCity.getBuildingHappiness(iBuilding) < 0 or
											pCity.getBuildingHealth(iBuilding) < 0
										)
									):
									iBuildingButton += 1
									if iBuildingButton == iData4:
										break

						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
						popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_2", (gc.getBuildingInfo(iBuilding).getDescription(),)))
						popupInfo.setData1(iData2)  # CityID
						popupInfo.setData2(iData3)  # iPlayer
						popupInfo.setData3(iBuilding)  # iBuilding
						popupInfo.setOnClickedPythonCallback("popupStatthalterSellBuilding")

						iValue = gc.getBuildingInfo(iBuilding).getProductionCost() // 4

						# Button 0: sell for Gold
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_3", (iValue,)), "Art/Interface/Buttons/Process/ProcessWealth.dds")
						# Button 1: sell for Prod
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_4", (iValue,)), ",Art/Interface/Buttons/Civics/Despotism.dds,Art/Interface/Buttons/mainmenu_techscreen_worldbuilder_popups_atlas.dds,6,8")
						# Button 2: sell for both
						iValue //= 2
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_5", (iValue,iValue)), "Art/Interface/Buttons/Actions/button_statthalter_einfluss.dds")
						# Cancel button
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
						popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
						popupInfo.addPopup(iData3)

				elif iData4 != -1 and iData5 != -1:
						pPlayer = gc.getPlayer(iData3)
						pCity = pPlayer.getCity(iData2)
						iBuilding = iData4

						if pCity.getNumRealBuilding(iBuilding) > 0:
								iValue = gc.getBuildingInfo(iBuilding).getProductionCost() // 4

								# für Geld verkaufen
								if iData5 == 0:
									pPlayer.changeGold(iValue)
									CyInterface().addMessage(iData3, True, 10, CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_6", (gc.getBuildingInfo(iBuilding).getDescription(),pCity.getName(),iValue)),
									"AS2D_COINS", 2, gc.getBuildingInfo(iBuilding).getButton(), ColorTypes(10), pCity.getX(), pCity.getY(), True, True)
								# für Prod verkaufen
								elif iData5 == 1:
									pCity.changeProduction(iValue)
									CyInterface().addMessage(iData3, True, 10, CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_7", (gc.getBuildingInfo(iBuilding).getDescription(),pCity.getName(),iValue)),
									"AS2D_BUILD_FORGE", 2, gc.getBuildingInfo(iBuilding).getButton(), ColorTypes(10), pCity.getX(), pCity.getY(), True, True)
								# teils teils
								elif iData5 == 2:
									iValue //= 2
									pPlayer.changeGold(iValue)
									pCity.changeProduction(iValue)
									CyInterface().addMessage(iData3, True, 10, CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_8", (gc.getBuildingInfo(iBuilding).getDescription(),pCity.getName(),iValue,iValue)),
									"AS2D_BUILD_FORGE", 2, gc.getBuildingInfo(iBuilding).getButton(), ColorTypes(10), pCity.getX(), pCity.getY(), True, True)

								pCity.setNumRealBuilding(iBuilding, 0)

def doMessageCityGrowing(pCity):
		if pCity is None or pCity.isNone():
				return

		if pCity.getFoodTurnsLeft() == 1 and pCity.foodDifference(True) > 0 and not pCity.isFoodProduction() and not pCity.AI_isEmphasize(5):

				# Inits
				iBuildingDorf = gc.getInfoTypeForString("BUILDING_KOLONIE")
				iBuildingStadt = gc.getInfoTypeForString("BUILDING_STADT")
				iBuildingProvinz = gc.getInfoTypeForString("BUILDING_PROVINZ")
				iBuildingMetropole = gc.getInfoTypeForString("BUILDING_METROPOLE")

				kBuildingDorf = gc.getBuildingInfo(iBuildingDorf)
				kBuildingStadt = gc.getBuildingInfo(iBuildingStadt)
				kBuildingProvinz = gc.getBuildingInfo(iBuildingProvinz)
				kBuildingMetropole = gc.getBuildingInfo(iBuildingMetropole)

				iPlayer = pCity.getOwner()
				# ---

				# MESSAGE: city will grow / Stadt wird wachsen
				iPop = pCity.getPopulation() + 1
				if gc.getPlayer(iPlayer).isOption(PlayerOptionTypes.PLAYEROPTION_PAE_MESSAGE_CITY_GROWTH):
					CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_WILL_GROW", (pCity.getName(), iPop)), None, 2, None, ColorTypes(13), 0, 0, False, False)

				# MESSAGE: city gets/is unhappy / Stadt wird/ist unzufrieden
				iBonusHealth = 0
				iBonusHappy = 0
				if iPop == iPopDorf:
						iBonusHealth = kBuildingDorf.getHealth()
						iBonusHappy = kBuildingDorf.getHappiness()
						# for iBonus in gc.getNumBonuses():
						# iAddHealth = kBuildingDorf.getBonusHealthChanges(iBonus)
						# if iAddHealth != -1:
						# iBonusHealth += iAddHealth
						# iAddHappy = kBuildingDorf.getBonusHappinessChanges(iBonus)
						# if iAddHappy != -1:
						# iBonusHappy += iAddHappy
				#elif iPop == iPopStadt and pCity.getNumRealBuilding(iBuildingStadt) == 0:
				elif iPop == iPopStadt and not pCity.isHasBuilding(iBuildingStadt):
						iBonusHealth = kBuildingStadt.getHealth()
						iBonusHappy = kBuildingStadt.getHappiness()
				elif iPop == iPopProvinz:
						iBonusHealth = kBuildingProvinz.getHealth()
						iBonusHappy = kBuildingProvinz.getHappiness()
				elif iPop == iPopMetropole:
						iBonusHealth = kBuildingMetropole.getHealth()
						iBonusHappy = kBuildingMetropole.getHappiness()

				if pCity.happyLevel() - pCity.unhappyLevel(0) + iBonusHappy <= 0:
						if pCity.happyLevel() - pCity.unhappyLevel(0) >= 0:
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GETS_UNHAPPY", (pCity.getName(),)),
												None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						else:
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_IS_UNHAPPY", (pCity.getName(),)), None,
												2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

				# MESSAGE: city gets/is unhealthy / Stadt wird/ist ungesund
				if pCity.goodHealth() - pCity.badHealth(False) + iBonusHealth <= 0:
						if pCity.goodHealth() - pCity.badHealth(False) >= 0:
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GETS_UNHEALTY", (pCity.getName(),)),
												None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						else:
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_IS_UNHEALTY", (pCity.getName(),)),
												None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)


# PAE War Weariness
def doWarWeariness(iPreviousOwner, iNewOwner):
		iPreviousTeam = gc.getPlayer(iPreviousOwner).getTeam()
		#pPreviousTeam = gc.getTeam(iPreviousTeam)
		iNewTeam = gc.getPlayer(iNewOwner).getTeam()
		pNewTeam = gc.getTeam(iNewTeam)

		# Verlierer: + 10% (nicht notwendig: Standard WarWeariness ist ausreichend)
		#iWarWeariness = pPreviousTeam.getWarWeariness(iNewTeam)
		#iWarWeariness = iWarWeariness + int(iWarWeariness / 3)
		#pPreviousTeam.changeWarWeariness(iNewTeam, iWarWeariness)

		# Gewinner: - 20%
		iWarWeariness = pNewTeam.getWarWeariness(iPreviousTeam)
		iWarWeariness = int(iWarWeariness * 0.2)
		pNewTeam.changeWarWeariness(iPreviousTeam, -iWarWeariness)


# PAE City status --------------------------
# Check City colony or province after events
# once getting a city: keep being a city
def doCheckCityState(pCity):
		if pCity is None or pCity.isNone():
				return

		iBuildingSiedlung = gc.getInfoTypeForString("BUILDING_SIEDLUNG")
		iBuildingKolonie = gc.getInfoTypeForString("BUILDING_KOLONIE")
		iBuildingCity = gc.getInfoTypeForString("BUILDING_STADT")
		iBuildingProvinz = gc.getInfoTypeForString("BUILDING_PROVINZ")
		iBuildingMetropole = gc.getInfoTypeForString("BUILDING_METROPOLE")

		# getNumBuilding instead getNumRealBuilding due of an c++ error
		if pCity.getNumBuilding(iBuildingSiedlung) == 0:
				pCity.setNumRealBuilding(iBuildingSiedlung, 1)

		if pCity.getPopulation() >= iPopDorf and pCity.getNumBuilding(iBuildingKolonie) == 0:
				pCity.setNumRealBuilding(iBuildingKolonie, 1)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_1", (pCity.getName(), 0)),
										"AS2D_WELOVEKING", 2, gc.getBuildingInfo(iBuildingKolonie).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
				if pCity.getProductionProcess() != -1:
						pCity.clearOrderQueue()

		if pCity.getPopulation() >= iPopStadt and pCity.getNumBuilding(iBuildingCity) == 0:
				pCity.setNumRealBuilding(iBuildingCity, 1)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_2", (pCity.getName(), 0)),
										"AS2D_WELOVEKING", 2, gc.getBuildingInfo(iBuildingCity).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
						# 7.22: wartenden Sklaven wecken, Sklavenmarkt ist jetzt moeglich
						doWakeUpSlave(pCity)
				if pCity.getProductionProcess() != -1:
						pCity.clearOrderQueue()

		if pCity.getPopulation() >= iPopProvinz and pCity.getNumBuilding(iBuildingProvinz) == 0:
				pCity.setNumRealBuilding(iBuildingProvinz, 1)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_3", (pCity.getName(), 0)),
										"AS2D_WELOVEKING", 2, gc.getBuildingInfo(iBuildingProvinz).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

		if pCity.getPopulation() >= iPopMetropole and pCity.getNumBuilding(iBuildingMetropole) == 0:
				pCity.setNumRealBuilding(iBuildingMetropole, 1)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_5", (pCity.getName(), 0)),
										"AS2D_WELOVEKING", 2, gc.getBuildingInfo(iBuildingMetropole).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

		# Falls extremer Bev.rueckgang: Meldungen von hoeheren Status beginnend
		if pCity.getPopulation() < iPopMetropole and pCity.getNumBuilding(iBuildingMetropole) == 1:
				pCity.setNumRealBuilding(iBuildingMetropole, 0)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_6", (pCity.getName(), 0)),
										"AS2D_PLAGUE", 2, gc.getBuildingInfo(iBuildingProvinz).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
		if pCity.getPopulation() < iPopProvinz and pCity.getNumBuilding(iBuildingProvinz) == 1:
				pCity.setNumRealBuilding(iBuildingProvinz, 0)
				if gc.getPlayer(pCity.getOwner()).isHuman():
						CyInterface().addMessage(pCity.getOwner(), True, 15, CyTranslator().getText("TXT_INFO_CITYSTATUS_4", (pCity.getName(), 0)),
										"AS2D_PLAGUE", 2, gc.getBuildingInfo(iBuildingCity).getButton(), ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

		# AI and its slaves
		if not gc.getPlayer(pCity.getOwner()).isHuman():
				PAE_Sklaven.doAIReleaseSlaves(pCity)


# 7.22: einen Sklaven in der Stadt wecken, wenn keiner wach ist
def doWakeUpSlave(pCity):
		iSlave = gc.getInfoTypeForString("UNIT_SLAVE")
		iOwner = pCity.getOwner()
		pPlot = pCity.plot()
		pSleeping = None
		for i in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(i)
				if pLoopUnit.getOwner() == iOwner and pLoopUnit.getUnitType() == iSlave:
						if not pLoopUnit.isWaiting():
								return
						if pSleeping is None:
								pSleeping = pLoopUnit
		if pSleeping is not None:
				pSleeping.getGroup().setActivityType(ActivityTypes.ACTIVITY_AWAKE)


# --------------------------------
# Methode auch in CvWorldBuilderScreen.py - immer beide aendern
def doCheckTraitBuildings(pCity):
		pOwner = gc.getPlayer(pCity.getOwner())
		# lokale Trait-Gebaeude
		iCreativeLocal = gc.getInfoTypeForString("BUILDING_TRAIT_CREATIVE_LOCAL")
		eTraitCreative = gc.getInfoTypeForString("TRAIT_CREATIVE")
		# Tech, ab der Creative_Local gesetzt wird
		iTechCreativeLocal = gc.getInfoTypeForString("TECH_ALPHABET")

		# Alle nicht passenden Gebaeude entfernen
		# Nur lokale hinzufuegen, globale nicht
		if pOwner.hasTrait(eTraitCreative) and gc.getTeam(pOwner.getTeam()).isHasTech(iTechCreativeLocal):
				pCity.setNumRealBuilding(iCreativeLocal, 1)
		else:
				pCity.setNumRealBuilding(iCreativeLocal, 0)


def doCheckGlobalTraitBuildings(iPlayer, pCity=None, iOriginalOwner=-1):
		pOwner = gc.getPlayer(iPlayer)
		lGlobal = [
				(gc.getInfoTypeForString("TRAIT_MARITIME"), gc.getInfoTypeForString("BUILDING_TRAIT_MARITIME_GLOBAL")),
				(gc.getInfoTypeForString("TRAIT_CREATIVE"), gc.getInfoTypeForString("BUILDING_TRAIT_CREATIVE_GLOBAL")),
				(gc.getInfoTypeForString("TRAIT_PHILOSOPHICAL"), gc.getInfoTypeForString("BUILDING_TRAIT_PHILOSOPHICAL_GLOBAL"))
		]

		for (iTrait, iBuilding) in lGlobal:
				# es wurde ein Traitbuilding erobert
				if pCity is not None and pCity.isHasBuilding(iBuilding):
						pCity.setNumRealBuilding(iBuilding, 0)
						if iOriginalOwner != -1:
								doCheckGlobalBuilding(iOriginalOwner, iBuilding)

				if pOwner.hasTrait(iTrait):
						doCheckGlobalBuilding(iPlayer, iBuilding)


# Methode fuer lokalen Gebrauch
def doCheckGlobalBuilding(iPlayer, iBuilding):
		pPlayer = gc.getPlayer(iPlayer)
		(loopCity, pIter) = pPlayer.firstCity(False)
		if loopCity is not None and not loopCity.isNone():
				loopCity.setNumRealBuilding(iBuilding, 1)
				iCount = 0
				while loopCity:
						if not loopCity.isNone() and loopCity.isHasBuilding(iBuilding):
								iCount += 1
								if iCount > 1:
										loopCity.setNumRealBuilding(iBuilding, 0)
						(loopCity, pIter) = pPlayer.nextCity(pIter, False)

# Begin Inquisition -------------------------------
def InquisitionPossible(pCity, pUnit):
		pCityPlayer = gc.getPlayer(pCity.getOwner())
		iUnitOwner = pUnit.getOwner()
		if pCity.getOwner() == iUnitOwner or gc.getTeam(pCityPlayer.getTeam()).isVassal(gc.getPlayer(iUnitOwner).getTeam()):
				iStateReligion = gc.getPlayer(iUnitOwner).getStateReligion()
				if iStateReligion != -1:
						if pCity.isHasReligion(iStateReligion):
								for iReligion in range(gc.getNumReligionInfos()):
										if pCity.isHasReligion(iReligion):
												if pCity.isHolyCityByType(iReligion) == 0:
														if iReligion != iStateReligion:
																if iReligion != gc.getUnitInfo(pUnit.getUnitType()).getPrereqReligion():
																		return True
		return False

def doInquisitorPersecution(pCity, pUnit):
		# Besitzer der Einheit entscheidet (auch in Vasallenstaedten, wie InquisitionPossible)
		pPlayer = gc.getPlayer(pUnit.getOwner())
		iPlayer = pPlayer.getID()

		iNumReligions = gc.getNumReligionInfos()
		# HI soll PopUp bekommen
		if pPlayer.isHuman():
				# Dies soll doppelte Popups in PB-Spielen vermeiden.
				if iPlayer == gc.getGame().getActivePlayer():
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
						popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_INQUISITION", (pCity.getName(), )))
						popupInfo.setData1(iPlayer)
						popupInfo.setData2(pCity.getID())
						popupInfo.setData3(pUnit.getID())
						popupInfo.setOnClickedPythonCallback("popupReliaustreibung")  # EntryPoints/CvScreenInterface und CvGameUtils / 704
						for iReligion in range(iNumReligions):
								if pCity.isHasReligion(iReligion) and iReligion != pPlayer.getStateReligion() and not pCity.isHolyCityByType(iReligion):
										if iReligion != gc.getUnitInfo(pUnit.getUnitType()).getPrereqReligion():
												popupInfo.addPythonButton(gc.getReligionInfo(iReligion).getText(), gc.getReligionInfo(iReligion).getButton())
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_INQUISITION_CANCEL", ("", )), "Art/Interface/Buttons/General/button_alert_new.dds")
						popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
						popupInfo.addPopup(iPlayer)


def doInquisitorPersecution2(iPlayer, iCity, iButton, iReligion, iUnit):
		pPlayer = gc.getPlayer(iPlayer)
		# PAE 7.24 Einheit schon weg (doppeltes Popup) oder Inquisitor hat in dieser Runde schon ausgetrieben
		pUnit = pPlayer.getUnit(iUnit)
		if pUnit is None or pUnit.isNone():
				return
		bInquisitorUnit = pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_INQUISITOR")
		if bInquisitorUnit and not pUnit.canMove():
				return
		# Popup (iReligion -1): Stadt ueber den Standort der Einheit, sie kann auch einem Vasallen gehoeren
		if iReligion == -1:
				pCity = pPlayer.getUnit(iUnit).plot().getPlotCity()
		else:
				pCity = pPlayer.getCity(iCity)
		szButton = gc.getUnitInfo(pPlayer.getUnit(iUnit).getUnitType()).getButton()
		iStateReligion = pPlayer.getStateReligion()
		iNumReligions = gc.getNumReligionInfos()
		# gets a list of all religions in the city except state religion
		lCityReligions = []
		for iReligionLoop in range(iNumReligions):
				if pCity.isHasReligion(iReligionLoop):
						# wie das Popup (doInquisitorPersecution): Religion des Missionars auslassen, sonst verrutschen die Buttons
						if pCity.isHolyCityByType(iReligionLoop) == 0 and iReligionLoop != iStateReligion and iReligionLoop != gc.getUnitInfo(pPlayer.getUnit(iUnit).getUnitType()).getPrereqReligion():
								lCityReligions.append(iReligionLoop)

		# Wenn die Religion ueber PopUp kommt, muss sie mittels Buttonreihenfolge gefunden werden
		if iReligion == -1:
				iReligion = lCityReligions[iButton]

		if iReligion != -1:
				if iReligion == iStateReligion:
						iHC = -25
				else:
						iHC = 25
				iChance = 50 + iHC + (len(lCityReligions) * 5)

				# PAE 7.24 Inquisitor: 60 Prozent, je Befoerderung I bis III 10 Prozent mehr
				iInquisitorLevel = 0
				if bInquisitorUnit:
						for iLevel in (1, 2, 3):
								if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_INQUISITOR%d" % iLevel)):
										iInquisitorLevel = iLevel
						iChance = 60 + iInquisitorLevel * 10

				# Does Persecution succeed
				bSuccess = CvUtil.myRandom(100, "pers_success") < iChance

				# PAE 7.24 Inquisitor bleibt bei Erfolg erhalten und steigt eine Stufe auf, sonst wird die Einheit geopfert
				if bInquisitorUnit and bSuccess:
						pUnit.finishMoves()
						if iInquisitorLevel < 3:
								iNewPromo = gc.getInfoTypeForString("PROMOTION_INQUISITOR%d" % (iInquisitorLevel + 1))
								pUnit.setHasPromotion(iNewPromo, True)
								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_GETS_PROMOTION", (pUnit.getName(), gc.getPromotionInfo(iNewPromo).getDescription())),
												"AS2D_IF_LEVELUP", 2, gc.getPromotionInfo(iNewPromo).getButton(), ColorTypes(13), pUnit.getX(), pUnit.getY(), True, True)
				else:
						# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
						pUnit.kill(True, -1)  # RAMK_CTD

				if bSuccess:
						pCity.setHasReligion(iReligion, 0, 0, 0)
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION", (pCity.getName(),)), "AS2D_PLAGUE", 2, szButton, ColorTypes(8), pCity.getX(), pCity.getY(), True, True)

						# remove its buildings
						iRange = gc.getNumBuildingInfos()
						for iBuildingLoop in range(iRange):
								if pCity.isHasBuilding(iBuildingLoop):
										pBuilding = gc.getBuildingInfo(iBuildingLoop)
										if pBuilding.getPrereqReligion() == iReligion:
												# Wunder sollen nicht betroffen werden
												iBuildingClass = pBuilding.getBuildingClassType()
												#thisBuildingClass = gc.getBuildingClassInfo(iBuildingClass)
												# if thisBuildingClass.getMaxGlobalInstances() == -1 \
												# and thisBuildingClass.getMaxTeamInstances() == -1 and thisBuildingClass.getMaxPlayerInstances() == -1:
												if not isWorldWonderClass(iBuildingClass) and not isTeamWonderClass(iBuildingClass) and not isNationalWonderClass(iBuildingClass):
														pCity.setNumRealBuilding(iBuildingLoop, 0)
														# if pPlayer.isHuman():
														# Meldung dass das Gebaeude zerstoert wurde
														# CyInterface().addMessage(iPlayer,True,15,CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION_Bildersturm",(pCity.getName(),)),"AS2D_PLAGUE",2,szButton,ColorTypes(8),pCity.getX(),pCity.getY(),True,True)

						# increasing Anger or Sympathy for an AI
						if iReligion in L.LMonoReligions:
								iRange = gc.getMAX_PLAYERS()
								for iSecondPlayer in range(iRange):
										pSecondPlayer = gc.getPlayer(iSecondPlayer)
										iSecTeam = pSecondPlayer.getTeam()
										pReligion = gc.getReligionInfo(iReligion)

										if gc.getTeam(iSecTeam).isHasMet(pPlayer.getTeam()):
												# increases Anger for all AIs which have this religion as State Religion
												if iReligion == pSecondPlayer.getStateReligion() and pSecondPlayer.isAlive():
														pSecondPlayer.AI_changeAttitudeExtra(iPlayer, -2)  # PAE 7.24 wie Meldung -2
												# increases Sympathy for all AIs which have the same State Religion as the inquisitor
												elif pPlayer.getStateReligion() == pSecondPlayer.getStateReligion() and pSecondPlayer.isAlive():
														pSecondPlayer.AI_changeAttitudeExtra(iPlayer, 1)

										# info for all
										if pSecondPlayer.isHuman():
												if gc.getTeam(iSecTeam).isHasMet(pPlayer.getTeam()):
														CyInterface().addMessage(iSecondPlayer, True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION_GLOBAL",
																(pCity.getName(), pReligion.getText())), None, 2, szButton, ColorTypes(10), pCity.getX(), pCity.getY(), True, True)

								# info for the player
								CyInterface().addMessage(iPlayer, True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION_GLOBAL_NEG",
										(pCity.getName(), pReligion.getText())), None, 2, szButton, ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
								CyInterface().addMessage(iPlayer, True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION_GLOBAL_POS",
										(pCity.getName(), pReligion.getText())), None, 2, szButton, ColorTypes(8), pCity.getX(), pCity.getY(), True, True)


				# Persecution fails
				elif pPlayer.isHuman():
					CyInterface().addMessage(iPlayer, True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_INQUISITION_FAIL", (pCity.getName(),)), "AS2D_SABOTAGE", 2, szButton, ColorTypes(7), pCity.getX(), pCity.getY(), True, True)


				# decrease population by 1, even if mission fails
				# PAE 7.11: decrease population by POP / 6 (min 1)
				iPop = pCity.getPopulation()
				if iPop > 1:
					iPopChange = max(1,iPop // 6)
					pCity.changePopulation(-iPopChange)
					doCheckCityState(pCity)

					# PAE 7.11 slaves and gold carts
					for i in range(iPopChange):
						pNewUnit = pPlayer.initUnit(gc.getInfoTypeForString("UNIT_SLAVE"), pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
						pNewUnit.finishMoves()
						pNewUnit = pPlayer.initUnit(gc.getInfoTypeForString("UNIT_GOLDKARREN"), pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
						pNewUnit.finishMoves()

				# PAE 7.12a: Gläubiger wandern aus
				PAE_Christen.doDiaspora(pCity, iReligion)

				# City Revolt 10%
				# ausgenommen ein echter Inquisitor macht die Austreibung
				if not bInquisitorUnit and CvUtil.myRandom(10, "pers_success_changeOccupationTimer") == 1:
					pCity.changeOccupationTimer(1)
		# ------

# end Inquisition / Religionsaustreibung


# PAE 7.24 nicht mehr aufgerufen, der Stadtaufstand kommt aus der Loyalitaet, siehe doLoyaltyRevolt
def doTurnCityRevolt(pCity):
		if pCity is None or pCity.isNone():
				return
		if pCity.getOwner() == gc.getBARBARIAN_PLAYER():
				return
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		pPlot = pCity.plot()
		bCityIsInRevolt = False
		iCityRevoltTurns = 4
		# Einheiten senken Dauer
		if pPlot.getNumUnits() > pCity.getPopulation():
				iCityRevoltTurns = 2

		# Conquered city (% culture / 10)
		iOriginalOwner = pCity.getOriginalOwner()
		if iOriginalOwner != gc.getBARBARIAN_PLAYER() and iOriginalOwner != iPlayer and gc.getPlayer(iOriginalOwner).isAlive():
				iForeignCulture = pPlot.calculateTeamCulturePercent(gc.getPlayer(iOriginalOwner).getTeam())
				if iForeignCulture >= 20:
						# Pro Einheit 1% Bonus
						if CvUtil.myRandom(100, "doTurnCityRevolt1") + pPlot.getNumDefenders(iPlayer) < iForeignCulture / 10:
								bCityIsInRevolt = True
								text = "TXT_KEY_MESSAGE_CITY_REVOLT_YEARNING"

		# Nation is in anarchy (10%, AI 5%)
		if not bCityIsInRevolt:
				if pPlayer.getAnarchyTurns() > 0:
						if pPlayer.isHuman():
								iTmp = 10
						else:
								iTmp = 20
						if CvUtil.myRandom(iTmp, "doTurnCityRevolt2") == 0:
								bCityIsInRevolt = True
								iCityRevoltTurns = pPlayer.getAnarchyTurns()
								text = "TXT_KEY_MESSAGE_CITY_REVOLT_ANARCHY"

		# city has no state religion (2%, AI 1.33%)
		if not bCityIsInRevolt:
				iRel = pPlayer.getStateReligion()
				if iRel != -1 and not pCity.isHasReligion(iRel) and not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_HENOTHEISM")):
						iBuilding = gc.getInfoTypeForString("BUILDING_STADT")
						if pCity.isHasBuilding(iBuilding):

								iTeam = pPlayer.getTeam()
								if gc.getTeam(iTeam).getBuildingClassCount(gc.getInfoTypeForString("BUILDINGCLASS_GREAT_PANTHEON")) == 0:

										if pPlayer.isHuman():
												iTmp = 50
										else:
												iTmp = 75
										if CvUtil.myRandom(iTmp, "doTurnCityRevolt3") == 0:
												bCityIsInRevolt = True
												text = "TXT_KEY_MESSAGE_CITY_REVOLT_RELIGION"

		# city is unhappy (3%, AI 1%)
		if not bCityIsInRevolt:
				if pCity.unhappyLevel(0) > pCity.happyLevel():
						if pPlayer.isHuman():
								iTmp = 30
						else:
								iTmp = 100
						if CvUtil.myRandom(iTmp, "doTurnCityRevolt4") == 0:
								bCityIsInRevolt = True
								text = "TXT_KEY_MESSAGE_CITY_REVOLT_UNHAPPINESS"

		# high taxes
		# 7.23 auch fuer KI, die KI haelt die Steuergrenze in der Mehrheit ihrer Staedte ein (DLL AI_doCommerce)
		if not bCityIsInRevolt:
				iTaxesLimit = getTaxesLimit(pPlayer)
				if pPlayer.getCommercePercent(0) > iTaxesLimit:
						iChance = int((pPlayer.getCommercePercent(0) - iTaxesLimit) / 10) # 7.23 je 10 Prozent ein Zufriedener, vorher 5
						# Pro Happy Citizen 5% Nachlass
						iChance = iChance - pCity.happyLevel() + pCity.unhappyLevel(0)
						if iChance > 0 and CvUtil.myRandom(100, "doTurnCityRevolt5") < iChance:
								bCityIsInRevolt = True
								iCityRevoltTurns = iChance
								text = "TXT_KEY_MESSAGE_CITY_REVOLT_TAXES"

		# PAE 7.18 game option Seth
		if not bCityIsInRevolt:
			if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_PAE_SETH):
				if pCity.happyLevel() < pCity.unhappyLevel(0):
					doStartCivilWar(pCity, 50, "Option Seth, unzufrieden")
					return

		# City Revolt PopUp / Human and AI
		if bCityIsInRevolt:

				# Human PopUp 675
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText(text, (pCity.getName(),)), "AS2D_REVOLTSTART", 2,
										"Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
						popupInfo.setText(CyTranslator().getText(text, (pCity.getName(),)))
						popupInfo.setData1(iPlayer)
						popupInfo.setData2(pCity.getID())
						popupInfo.setData3(iCityRevoltTurns)
						popupInfo.setOnClickedPythonCallback("popupRevoltPayment")
						iGold = int(pCity.getPopulation() * (1 + pPlayer.getCurrentEra()))
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_1", (iGold*2,)), "")
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_2", (iGold,)), "")
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_CANCEL", ()), "")
						popupInfo.addPopup(iPlayer)

				# AI will pay (75%) if they have the money
				elif CvUtil.myRandom(100, "doTurnCityRevolt6") < 75: # 7.23 vorher 25
						if pPlayer.getGold() > pCity.getPopulation() * 10:
								iBetrag = pCity.getPopulation() * 10
								iChance = 10
						elif pPlayer.getGold() > pCity.getPopulation() * 5:
								iBetrag = pCity.getPopulation() * 5
								iChance = 25
						else:
								iBetrag = 0
								iChance = 50
						pPlayer.changeGold(-iBetrag) # 7.23 zahlen statt bekommen
						# even though, there is a chance of revolting
						if CvUtil.myRandom(100, "doTurnCityRevolt7") < iChance:
								# pCity.setOccupationTimer(iCityRevoltTurns)
								#doCityRevolt(pCity, iCityRevoltTurns)
								doStartCivilWar(pCity, 100, "%s, trotz %d Gold" % (text.replace("TXT_KEY_MESSAGE_CITY_REVOLT_", "Aufstand "), iBetrag))
				else:
						# pCity.setOccupationTimer(iCityRevoltTurns)
						#doCityRevolt(pCity, iCityRevoltTurns)
						doStartCivilWar(pCity, 100, "%s, nichts bezahlt" % text.replace("TXT_KEY_MESSAGE_CITY_REVOLT_", "Aufstand "))

				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Stadtrevolte PopUp (Zeile 4222)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# City Revolt
				# iTurns = deaktiv


def doCityRevolt(pCity, iTurns):
		if pCity is None or pCity.isNone():
			return

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("City Revolt (Zeile 6485)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		if iTurns < 2:
			iTurns = 2

		pPlot = pCity.plot()
		# Einheiten stilllegen
		iRange = pPlot.getNumUnits()
		for iUnit in range(iRange):
			pLoopUnit = pPlot.getUnit(iUnit)
			if pLoopUnit:
				iDamage = pLoopUnit.getDamage()
				if iDamage < 30:
					pLoopUnit.changeDamage(30, False)
				#if CvUtil.myRandom(2, "cityRevolt") == 1:
				#	pLoopUnit.setImmobileTimer(iTurns)

		# Stadtaufruhr
		pCity.changeHurryAngerTimer(iTurns)
		#pCity.changeOccupationTimer (iTurns)
		pCity.setOccupationTimer(iTurns)

		# iPlayer = pCity.getOwner()
		# pPlayer = gc.getPlayer(iPlayer)
#    if gc.getNumEventTriggerInfos() > 0: # prevents mods that don't have events from getting an error
#       iEvent = CvUtil.findInfoTypeNum(gc.getEventTriggerInfo, gc.getNumEventTriggerInfos(),'EVENTTRIGGER_DESPOT_REVOLT')
#       if iEvent != -1 and gc.getGame().isEventActive(iEvent):
#          triggerData = pPlayer.initTriggeredData(iEvent, True, -1, pCity.getX(), pCity.getY(), iPlayer, pCity.getID(), -1, -1, -1, -1)
#       else: pCity.setOccupationTimer(2)
#    else: pCity.setOccupationTimer(2)


# --- renegading city
# A nearby city of pCity will revolt
def doNextCityRevolt(iX, iY, iOwner, iAttacker):
		if iOwner != -1 and iOwner != gc.getBARBARIAN_PLAYER():
			pOwner = gc.getPlayer(iOwner)
			if pOwner.getNumCities() > 1:
				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Next City Revolt (Zeile 4766)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Stadtentfernung messen und naeheste Stadt definieren / die Stadt soll innerhalb 10 Plots entfernt sein.
				iRevoltCity = -1
				iCityCheck = -1
				# City with forbidden palace shall not revolt
				# ~ if gc.getTeam(pOwner.getTeam()).isHasTech(gc.getInfoTypeForString('TECH_POLYARCHY')): iBuilding = gc.getInfoTypeForString('BUILDING_PRAEFECTUR')
				# ~ else: iBuilding = gc.getInfoTypeForString('BUILDING_PROVINZPALAST')
				for pLoopCity in CvUtil.getCities(pOwner):
					if pLoopCity is not None and not pLoopCity.isNone():
						# 31.08.25: rausgenommen: and not pLoopCity.isGovernmentCenter()
						if not pLoopCity.isCapital() and pLoopCity.getOccupationTimer() < 1 and pLoopCity.getOwner() != iAttacker:
							if pLoopCity.getPopulation() < pLoopCity.plot().getNumDefenders(iOwner):
								tmpX = pLoopCity.getX()
								tmpY = pLoopCity.getY()
								iBetrag = plotDistance(iX, iY, tmpX, tmpY)
								if iBetrag > 0 and iBetrag < 11 and (iCityCheck == -1 or iCityCheck > iBetrag):
									iCityCheck = iBetrag
									iRevoltCity = pLoopCity.getID()
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("CityID",iRevoltCity)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Betrag",iBetrag)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Revolt",iRevoltCity)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Stadt soll revoltieren
				if iRevoltCity != -1:
					pCity = pOwner.getCity(iRevoltCity)
					# pCity.setOccupationTimer(3)
					doCityRevolt(pCity, 3)

					# Message for the other city revolt
					if gc.getPlayer(iAttacker).isHuman():
						iRand = 1 + CvUtil.myRandom(6, "msg_cityRevolt")
						CyInterface().addMessage(iAttacker, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_REVOLTS_1_"+str(iRand), (pCity.getName(), 0)),
								"AS2D_REVOLTSTART", 2, "Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
					if gc.getPlayer(iOwner).isHuman():
						iRand = 1 + CvUtil.myRandom(6, "msg_ownerCityRevolt")
						CyInterface().addMessage(iOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_REVOLTS_2_"+str(iRand), (pCity.getName(), 0)),
								"AS2D_REVOLTSTART", 2, "Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

			# --- next city revolt


# PAE 7.23 KI-Log: Buergerkrieg
def logCivilWar(pCity, iLevel, szText):
		iPlayer = pCity.getOwner()
		pPlot = pCity.plot()
		iUnits = 0
		for i in range(pPlot.getNumUnits()):
				pUnit = pPlot.getUnit(i)
				if pUnit.getOwner() == iPlayer and pUnit.isMilitaryHappiness():
						iUnits += 1
		szCapital = ""
		if pCity.isCapital():
				szCapital = " (Hauptstadt)"
		gc.getGame().logAIDecision(iLevel, "%s/P%d BUERGERKRIEG %s%s bei %d,%d: %s | Bevoelkerung %d, Einheiten %d" % (
				gc.getCivilizationInfo(gc.getPlayer(iPlayer).getCivilizationType()).getType().replace("CIVILIZATION_", ""), iPlayer,
				pCity.getName().encode("latin-1", "replace"), szCapital, pCity.getX(), pCity.getY(), szText, pCity.getPopulation(), iUnits))


def doCityCheckRevoltEnd(pCity):
		if pCity is None or pCity.isNone():
				return False
		pPlot = pCity.plot()
		iRange = pPlot.getNumUnits()
		for iUnit in range(iRange):
				pUnit = pPlot.getUnit(iUnit)
				# General oder Rhetoriker
				if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RHETORIK")) or pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_LEADER")):
						if pCity.getOccupationTimer() > 0:
								pCity.setOccupationTimer(0)
						if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
								logCivilWar(pCity, 1, "beendet, Grund: General oder Rhetoriker in der Stadt")
								pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 0)
						pPlayer = gc.getPlayer(pCity.getOwner())
						if pPlayer.isHuman():
								CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_1", (pCity.getName(),)), "AS2D_WELOVEKING", 2,
												gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
						return True
		return False


def doDesertification(pCity, pUnit):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iCurrentEra = pPlayer.getCurrentEra()
		iUnitCombatType = pUnit.getUnitCombatType()
		if iCurrentEra > 0 and iUnitCombatType > 0:
				if iUnitCombatType in [gc.getInfoTypeForString("UNITCOMBAT_ARCHER"), gc.getInfoTypeForString("UNITCOMBAT_SKIRMISHER")]:
						return

				lNoForgeUnit = [
						gc.getInfoTypeForString("UNIT_WARRIOR"),
						gc.getInfoTypeForString("UNIT_AXEWARRIOR"),
						gc.getInfoTypeForString("UNIT_LIGHT_SPEARMAN"),
						gc.getInfoTypeForString("UNIT_HUNTER"),
						gc.getInfoTypeForString("UNIT_SCOUT"),
						gc.getInfoTypeForString("UNIT_MOUNTED_SCOUT"),
						gc.getInfoTypeForString("UNIT_WORKBOAT"),
						gc.getInfoTypeForString("UNIT_DRUIDE"),
						gc.getInfoTypeForString("UNIT_BRAHMANE"),
						gc.getInfoTypeForString("UNIT_HORSE"),
						gc.getInfoTypeForString("UNIT_CAMEL"),
						gc.getInfoTypeForString("UNIT_ELEFANT")
				]

				if pUnit.getUnitType() not in lNoForgeUnit:
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Waldrodung",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

						iLager = gc.getInfoTypeForString("IMPROVEMENT_CAMP")
						iHolzLager = gc.getInfoTypeForString("IMPROVEMENT_LUMBER_CAMP")
						iMine = gc.getInfoTypeForString("IMPROVEMENT_MINE")

						iFeatForest = gc.getInfoTypeForString("FEATURE_FOREST")
						iFeatSavanna = gc.getInfoTypeForString("FEATURE_SAVANNA")
						iFeatJungle = gc.getInfoTypeForString("FEATURE_JUNGLE")
						iFeatDichterWald = gc.getInfoTypeForString("FEATURE_DICHTERWALD")

						lFeatures = [iFeatForest, iFeatSavanna, iFeatJungle, iFeatDichterWald]
						# nicht bei Zedernholz
						iBonusZedern = gc.getInfoTypeForString("BONUS_ZEDERNHOLZ")

						# Einen guenstigen Plot auswaehlen
						# Priority:
						# 1. Leerer Wald oder Mine
						# 2. Leere Savanne
						# 3. Leerer Dschungel
						# 4. Bewirtschaftetes Feld mit Wald aber ohne Holzlager
						# 5. Dichter Wald
						# 6. Wald im feindlichen Terrain (-1 Beziehung zum Nachbarn), aber nur wenn kein Holzlager drauf is
						PlotArray1 = []
						PlotArray2 = []
						PlotArray3 = []
						PlotArray4 = []
						PlotArray5 = []
						PlotArray6 = []
						PlotArrayX = []

						for iI in range(gc.getNUM_CITY_PLOTS()):
								pLoopPlot = pCity.getCityIndexPlot(iI)
								if pLoopPlot is not None and not pLoopPlot.isNone():
										iPlotFeature = pLoopPlot.getFeatureType()
										if iPlotFeature in lFeatures:
												iPlotImprovement = pLoopPlot.getImprovementType()
												iLoopPlayer = pLoopPlot.getOwner()
												if pLoopPlot.getBonusType(iLoopPlayer) != iBonusZedern:
														if iLoopPlayer == iPlayer:
																if iPlotImprovement == iMine:
																		PlotArray1.append(pLoopPlot)
																if iPlotImprovement == -1:
																		if iPlotFeature == iFeatForest:
																				PlotArray1.append(pLoopPlot)
																		elif iPlotFeature == iFeatSavanna:
																				PlotArray2.append(pLoopPlot)
																		elif iPlotFeature == iFeatJungle:
																				PlotArray3.append(pLoopPlot)
																		elif iPlotFeature == iFeatDichterWald:
																				PlotArray5.append(pLoopPlot)
																elif iPlotImprovement != iHolzLager and iPlotImprovement != iLager:
																		PlotArray4.append(pLoopPlot)

														elif iPlotImprovement != iHolzLager and iPlotImprovement != iLager:
																if iPlotFeature != iFeatDichterWald:
																		# PAE V: no unit on the plot (Holzraub)
																		if pLoopPlot.getNumUnits() == 0:
																				PlotArray6.append(pLoopPlot)

						# Plot wird ausgewaehlt, nach Prioritaet zuerst immer nur Wald checken, wenn keine mehr da, dann Savanne, etc...
						# Wald: Chance: Bronzezeit: 4%, Eisenzeit: 5%, Klassik: 6%
						if PlotArray1:
								iChance = 30 - iCurrentEra * 5
								if CvUtil.myRandom(iChance, "des1") == 0:
										PlotArrayX = PlotArray1
						# Savanne: Bronze: 5%, Eisen: 10%, Klassik: 20%
						elif PlotArray2:
								iChance = 20 - iCurrentEra * 5
								if CvUtil.myRandom(iChance, "des2") == 0:
										PlotArrayX = PlotArray2
						# Dschungel: wie Wald
						elif PlotArray3:
								iChance = 30 - iCurrentEra * 5
								if CvUtil.myRandom(iChance, "des3") == 0:
										PlotArrayX = PlotArray3
						# Bewirt. Feld ohne Holzlager: wie Savanne
						elif PlotArray4:
								iChance = 20 - iCurrentEra * 5
								if CvUtil.myRandom(iChance, "des4") == 0:
										PlotArrayX = PlotArray4
						# Dichter Wald: Bronze: 2%, Eisen: 2.5%, Klassik: 3%
						elif PlotArray5:
								iChance = 60 - iCurrentEra * 10
								if CvUtil.myRandom(iChance, "des5") == 0:
										PlotArrayX = PlotArray5

						# Ausl. Feld 10%, erst wenn es nur mehr 1 Waldfeld gibt (das soll auch bleiben)
						if len(PlotArray1) + len(PlotArray2) + len(PlotArray3) + len(PlotArray4) + len(PlotArray5) < 2:
								PlotArrayX = []  # Feld leeren
								if PlotArray6 and CvUtil.myRandom(10, "des6") == 0:
										PlotArrayX = PlotArray6

						# Gibts einen Waldplot
						if PlotArrayX:
								iPlot = CvUtil.myRandom(len(PlotArrayX), "des7")
								pPlot = PlotArrayX[iPlot]
								iPlotPlayer = pPlot.getOwner()
								# Auswirkungen Feature (Wald) entfernen, Holzlager entfernen, Nachbar checken
								# Feature (Wald) entfernen
								# Dichten Wald zu normalen Wald machen
								if pPlot.getFeatureType() == iFeatDichterWald:
										pPlot.setFeatureType(iFeatForest, 0)
								else:
										pPlot.setFeatureType(-1, 0)
										# Lumber camp entfernen
										# Flunky: Holzlager-Felder werden garnicht erst ausgewaehlt
										#if PlotArrayX[iPlot].getImprovementType() == iHolzLager: PlotArrayX[iPlot].setImprovementType(-1)

								# Meldung
								# Attention: AS2D_CHOP_WOOD is additional defined in XML/Audio/Audio2DScripts.xml   (not used, AS2D_BUILD_FORGE instead)
								if iPlotPlayer == iPlayer:
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_RODUNG_1", (pCity.getName(), 0)), 'AS2D_BUILD_FORGE', 2,
														',Art/Interface/Buttons/Builds/BuildChopDown.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,7,8', ColorTypes(7), pPlot.getX(), pPlot.getY(), True, True)

								elif iPlotPlayer > -1 and iPlotPlayer != gc.getBARBARIAN_PLAYER():
										pPlotPlayer = gc.getPlayer(iPlotPlayer)
										if pPlayer.isHuman():
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_RODUNG_2", (pPlotPlayer.getCivilizationShortDescription(0), pPlotPlayer.getCivilizationAdjective(1))), 'AS2D_BUILD_FORGE',
															2, ',Art/Interface/Buttons/Builds/BuildChopDown.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,7,8', ColorTypes(7), pPlot.getX(), pPlot.getY(), True, True)
										if pPlotPlayer.isHuman():
												CyInterface().addMessage(iPlotPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_RODUNG_3", (pPlayer.getCivilizationShortDescription(0), 0)), 'AS2D_BUILD_FORGE', 2,
															',Art/Interface/Buttons/Builds/BuildChopDown.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,7,8', ColorTypes(7), pPlot.getX(), pPlot.getY(), True, True)
										pPlotPlayer.AI_changeAttitudeExtra(iPlayer, -1)

		# Feature Waldrodung Ende

# Emigrant -----------------
def doEmigrant(pCity, pUnit):
		pPlot = pCity.plot()

		# Kultur der Unit auslesen
		txt = CvUtil.getScriptData(pUnit, ["p", "t"])
		if txt != "":
				iUnitCulture = int(txt)
		else:
				iUnitCulture = pUnit.getOwner()

		# Kultur der Stadt auslesen
		iMaxCulture = 0
		iMaxPlayers = gc.getMAX_PLAYERS()
		for iPlayer in range(iMaxPlayers):
			iMaxCulture += pPlot.getCulture(iPlayer)
			# ***TEST***
			#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iPlayer",iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)
			#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iCulture",pPlot.getCulture(iPlayer))), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iMaxCulture",iMaxCulture)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Kultur der Stadt anpassen
		iCultureProportion = 1.0 - (1.0 / (pCity.getPopulation() + 1))
		iCultureRest = 0
		for iPlayer in range(iMaxPlayers):
			iCulture = pPlot.getCulture(iPlayer)
			if iCulture > 0:
				iCulture = int(iCulture * iCultureProportion)
				pPlot.setCulture(iPlayer, iCulture, True)
				iCultureRest += iCulture
		# PAE 7.24 Auswanderer bekommt nur den frei gewordenen Anteil 1 / neue Pop dazu
		iCulture = iMaxCulture - iCultureRest
		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iUnitCulture",iCulture)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		pPlot.changeCulture(iUnitCulture, iCulture, True)

		# Religion (ab PAE VII)
		txt = CvUtil.getScriptData(pUnit, ["rel", "t"])
		if txt != "":
				iReligion = int(txt)
				if not pCity.isHasReligion(iReligion):
						pCity.setHasReligion(iReligion, 1, 1, 0)

		pUnit.kill(True, -1)  # RAMK_CTD

		pCity.changePopulation(1)
		# PAE Provinzcheck
		doCheckCityState(pCity)

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Emigrant 2 City (Zeile 6458)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)


# disband city
def doDisbandCity(pCity, pUnit, pPlayer):
		# PAE 7.24 Option Staedte mit Weltwunder nicht abreissbar
		if pCity.isWonderRazeProtected():
				return
		iRand = CvUtil.myRandom(10, "disbandCity")
		if iRand < 9:

				# Missionar
				getCityMissionar(pCity, pCity.getOwner())

				# Emigrant (update: cannot found cities)
				#if not isCityState(pCity.getOwner()):
				iUnitType = gc.getInfoTypeForString("UNIT_EMIGRANT")
				pNewUnit = pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
				PAE_Unit.setUnitCulture(pNewUnit)
				PAE_Unit.setUnitReligion(pNewUnit)
				pNewUnit.finishMoves()
				pUnit.finishMoves()

				CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_DISBAND_CITY_OK",
												(pCity.getName(),)), "AS2D_PILLAGE", 2, None, ColorTypes(13), pCity.getX(), pCity.getY(), False, False)
				pPlayer.disband(pCity)

		else:
				CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_DISBAND_CITY_NOT_OK",
												(pCity.getName(),)), "AS2D_CITY_REVOLT", 2, None, ColorTypes(7), pCity.getX(), pCity.getY(), False, False)
				# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
				pUnit.kill(True, -1)  # RAMK_CTD

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Emigrant disbands/shrinks City (Zeile 6474)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)


# Spreading Plague -------------------------
def doSpreadPlague(pCity):
		pCityOrig = pCity
		iX = pCity.getX()
		iY = pCity.getY()
		iBuildingPlague = gc.getInfoTypeForString('BUILDING_PLAGUE')
		bSpread = False

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Pestausbreitung (Zeile 4818)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Umkreis von 5 Feldern
		iRange = 5
		iCityCheck = 0
		for i in range(-iRange, iRange+1):
				for j in range(-iRange, iRange+1):
						sPlot = plotXY(iX, iY, i, j)
						if sPlot.isCity():
								sCity = sPlot.getPlotCity()
								if sCity.isConnectedTo(pCity) and not sCity.isHasBuilding(iBuildingPlague) and sCity.getPopulation() > 3:
										tmpX = sCity.getX()
										tmpY = sCity.getY()
										iBetrag = plotDistance(iX, iY, tmpX, tmpY)
										if iBetrag > 0 and (not bSpread or iCityCheck > iBetrag):
												iCityCheck = iBetrag
												PlagueCity = sCity
												bSpread = True

		# Handelsstaedte dieser Stadt
		if not bSpread:
				iTradeRoutes = pCity.getTradeRoutes()
				for i in range(iTradeRoutes):
						sCity = pCity.getTradeCity(i)
						if not sCity.isHasBuilding(iBuildingPlague) and sCity.getPopulation() > 3:
								PlagueCity = sCity
								bSpread = True
								break

		# Ausbreiten
		if bSpread:
				pCity = PlagueCity
				iPlayer = PlagueCity.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				iThisTeam = pPlayer.getTeam()
				# team = gc.getTeam(iThisTeam)

				#iMedicine1 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE1')
				#iMedicine2 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE2')
				#iMedicine3 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE3')
				#iMedicine4 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_HEILKUNDE')

				# City Revolt
				#if team.isHasTech(iMedicine1) or  team.isHasTech(iMedicine2) or  team.isHasTech(iMedicine3) or  team.isHasTech(iMedicine4): pCity.setOccupationTimer(2)
				# else: pCity.setOccupationTimer(3)

				# message for all
				iRange = gc.getMAX_PLAYERS()
				for iSecondPlayer in range(iRange):
						pSecondPlayer = gc.getPlayer(iSecondPlayer)
						if pSecondPlayer.isHuman():
								iSecTeam = pSecondPlayer.getTeam()
								if gc.getTeam(iSecTeam).isHasMet(iThisTeam):
										if pSecondPlayer.isHuman():
												CyInterface().addMessage(iSecondPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_SPREAD", (pCityOrig.getName(), pCity.getName())),
																"AS2D_PLAGUE", 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_SPREAD", (pCityOrig.getName(), pCity.getName())),
										"AS2D_PLAGUE", 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
				# end message

				# Plague building gets added into city => culture -50
				pCity.setNumRealBuilding(iBuildingPlague, 1)
				# PAE 7.24 Christenstadt: Buergerkrieg
				PAE_Christen.doDisasterCivilWar(pCity, "Pest")
				# --- plague spread


# Provinz Rebellion / Statthalter
def doProvinceRebellion(pCity):
		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Provinzrebellion (Zeile 4578)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		if pCity is None or pCity.isNone():
				return

		if pCity.isCapital():
				return

		iPlayer = pCity.getOwner()
		# pPlayer = gc.getPlayer(iPlayer)
		# iBuilding = gc.getInfoTypeForString('BUILDING_PROVINZPALAST')

		iNewOwner = gc.getBARBARIAN_PLAYER()
		iOriginal = pCity.getOriginalOwner()

		iMaxPlayers = gc.getMAX_PLAYERS()
		# iNewOwner herausfinden
		# 1. Moeglichkeit: gab es einen Vorbesitzer
		if iOriginal != iPlayer and (gc.getPlayer(iOriginal).isAlive() or gc.getGame().countCivPlayersAlive() < iMaxPlayers):
				iNewOwner = iOriginal
		# 2. Moeglichkeit: Spieler mit hoechster Kultur heraussuchen
		else:
				iPlayerHC = pCity.findHighestCulture()
				if iPlayerHC != iPlayer and iPlayerHC != -1 and gc.getPlayer(iPlayerHC).isAlive():
						iNewOwner = iPlayerHC
				# 3. Moeglichkeit: weitere Spieler mit Fremdkultur
				else:
						PlayerArray = []
						for i in range(iMaxPlayers):
								if i != iPlayer:
										if gc.getPlayer(i).isAlive() and pCity.getCulture(i) > 0:
												PlayerArray.append(i)
						if PlayerArray:
								iRand = CvUtil.myRandom(len(PlayerArray), "provReb")
								iNewOwner = PlayerArray[iRand]
		# ----------------

		# Radius 5x5 Plots und dessen Staedte checken
		iRange = 5
		iX = pCity.getX()
		iY = pCity.getY()
		for i in range(-iRange, iRange+1):
				for j in range(-iRange, iRange+1):
						loopPlot = plotXY(iX, iY, i, j)
						if loopPlot and not loopPlot.isNone():
								if loopPlot.isCity():
										loopCity = loopPlot.getPlotCity()
										if pCity.getID() != loopCity.getID() and not loopCity.isGovernmentCenter() and loopCity.getOwner() == iPlayer:
												iLoopX = iX+i
												iLoopY = iY+j
												iChance = 100
												for i2 in range(-iRange, iRange+1):
														for j2 in range(-iRange, iRange+1):
																loopPlot2 = plotXY(iLoopX, iLoopY, i2, j2)
																if loopPlot2 and not loopPlot2.isNone():
																		if loopPlot2.isCity():
																				loopCity2 = loopPlot2.getPlotCity()
																				if pCity.getID() != loopCity2.getID():
																						if loopCity2.isCapital():
																								iChance = 0
																								break
																						elif loopCity2.isGovernmentCenter():
																								iChance = 50
														if iChance == 0:
																break
												if CvUtil.myRandom(100, "provReb2") < iChance:
														doRenegadeCity(loopCity, iNewOwner, None)
		doRenegadeCity(pCity, iNewOwner, None)


# PAE 7.23 Loyalitaet der Stadt
# Start 50, Pluspunkte und weiche Abzuege, harte Abzuege nur mit Feind vor der Stadt, nach oben offen, unten 0
# Ueberlaufen beim Tod eines Verteidigers und Kapitulation je Runde: Chance (50 - Loyalitaet) / 4

LLoyaltyNoFortification = []


def getLoyaltyFortifications(pCity):
		# Befestigungen: Gebaeude mit Verteidigung, ohne Religionsgebaeude, Palast, Kolonie und Corp
		iNum = 0
		for iBuilding in range(gc.getNumBuildingInfos()):
				if pCity.getNumRealBuilding(iBuilding) > 0 and isLoyaltyFortification(iBuilding):
						iNum += 1
		return iNum


def isLoyaltyFortification(iBuilding):
		global LLoyaltyNoFortification
		if not LLoyaltyNoFortification:
				LLoyaltyNoFortification = [gc.getInfoTypeForString("BUILDING_PALACE"), gc.getInfoTypeForString("BUILDING_KOLONIE"), gc.getInfoTypeForString("BUILDING_CORP1")]
		pInfo = gc.getBuildingInfo(iBuilding)
		return pInfo.getDefenseModifier() > 0 and pInfo.getReligionType() == -1 and pInfo.getPrereqReligion() == -1 and iBuilding not in LLoyaltyNoFortification


def getLoyaltyBuildingNames(pCity):
		# PAE 7.23 Namen aller Gebaeude mit +3 Loyalitaet aus der Liste LLoyaltyBuildings, Befestigungen zaehlen nur beim Schutz
		lLoyal = [gc.getInfoTypeForString(szBuilding) for szBuilding in LLoyaltyBuildings]
		lNames = []
		for iBuilding in range(gc.getNumBuildingInfos()):
				if iBuilding in lLoyal and pCity.isHasBuilding(iBuilding):
						lNames.append(gc.getBuildingInfo(iBuilding).getDescription())
		return lNames


def getUnitLoyaltyStrength(pUnit):
		# Kampfstaerke mit eigenen Befoerderungen, ohne Gelaende und Mauer, mal Anteil der Lebenspunkte
		iMaxHP = max(1, pUnit.maxHitPoints())
		iStr = pUnit.baseCombatStr() * (100 + pUnit.getExtraCombatPercent())
		return max(0, iStr * pUnit.currHitPoints() / iMaxHP)


def getLoyaltySiege(pCity):
		# Feind vor der Stadt: Landkampfeinheiten von Kriegsgegnern auf den 8 Nachbarfeldern (keine Tiere)
		# Rueckgabe: iEnemyStr, iOwnStr, iStrongestEnemy (Spieler), bCanEnter (Landeinheit des Staerksten im gleichen Gebiet), iEnemyUnits
		iOwner = pCity.getOwner()
		pTeam = gc.getTeam(gc.getPlayer(iOwner).getTeam())
		pPlot = pCity.plot()
		dEnemy = {}
		iEnemyUnits = 0
		lCanEnter = []
		for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
				loopPlot = plotDirection(pPlot.getX(), pPlot.getY(), DirectionTypes(iI))
				if loopPlot is None or loopPlot.isNone() or loopPlot.isWater():
						continue
				for iUnit in range(loopPlot.getNumUnits()):
						pLoopUnit = loopPlot.getUnit(iUnit)
						if not pLoopUnit.canFight() or pLoopUnit.getDomainType() != DomainTypes.DOMAIN_LAND:
								continue
						if pLoopUnit.getUnitAIType() == UnitAITypes.UNITAI_ANIMAL:
								continue
						iLoopOwner = pLoopUnit.getOwner()
						if not pTeam.isAtWar(gc.getPlayer(iLoopOwner).getTeam()):
								continue
						dEnemy[iLoopOwner] = dEnemy.get(iLoopOwner, 0) + getUnitLoyaltyStrength(pLoopUnit)
						iEnemyUnits += 1
						if loopPlot.getArea() == pPlot.getArea() and iLoopOwner not in lCanEnter:
								lCanEnter.append(iLoopOwner)
		iEnemyStr = 0
		iStrongest = -1
		iBest = -1
		for iLoopOwner in dEnemy:
				iEnemyStr += dEnemy[iLoopOwner]
				if dEnemy[iLoopOwner] > iBest:
						iBest = dEnemy[iLoopOwner]
						iStrongest = iLoopOwner
		iOwnStr = 0
		for iUnit in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(iUnit)
				if pLoopUnit.getOwner() == iOwner and pLoopUnit.canDefend(pPlot):
						iOwnStr += getUnitLoyaltyStrength(pLoopUnit)
		return iEnemyStr, iOwnStr, iStrongest, iStrongest in lCanEnter, iEnemyUnits


# PAE 7.23 Felder bis zum naechsten eigenen Regierungssitz, 0 wenn es keinen gibt
def getGovCenterDistance(pCity):
		iBest = -1
		pPlayer = gc.getPlayer(pCity.getOwner())
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone() and loopCity.isGovernmentCenter():
						iLoop = plotDistance(loopCity.getX(), loopCity.getY(), pCity.getX(), pCity.getY())
						if iBest == -1 or iLoop < iBest:
								iBest = iLoop
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		return max(0, iBest)


def getLoyalty(pCity, bDetails=False, lLog=None):
		# Rueckgabe: iLoyalty, iStrongestEnemy (-1 ohne Feind vor der Stadt), bCanEnter, lLines (nur mit bDetails)
		iOwner = pCity.getOwner()
		pPlayer = gc.getPlayer(iOwner)
		pPlot = pCity.plot()
		# PAE 7.23 Barbaren ohne Abzug fuer Steuern, fehlende Staatsreligion und Anarchie
		bBarbarian = iOwner == gc.getBARBARIAN_PLAYER()
		lLines = []

		# PAE 7.23 Einzelwerte fuer das KI-Log, nur wenn eine Liste lLog uebergeben wird
		def addLog(szKey, iValue, args):
				if lLog is not None and iValue != 0:
						szLog = "%s %+d" % (szKey.replace("TXT_KEY_LOYALTY_", "").replace("STATUS", "POPULATION"), iValue)
						if args:
								szLog += " (" + "/".join([str(i) for i in args]) + ")"
						lLog.append(szLog)

		def addPlus(szKey, iValue, args=()):
				addLog(szKey, iValue, args)
				if bDetails:
						addLine(CyTranslator().getText(szKey, (u"%+d" % iValue,) + args), iValue)

		# PAE 7.23 Pluszeilen ohne Wert grau, bleiben als Hinweis stehen
		def addLine(szText, iValue):
				if iValue == 0:
						szText = CyTranslator().changeTextColor(szText, gc.getInfoTypeForString("COLOR_GREY"))
				lLines.append(szText)

		# PAE 7.23 Belagerungswerte sind meist Abzuege, darum 0 als -0 anzeigen, Plus nur bei echtem Bonus
		def addSiege(szKey, iValue, args=()):
				addLog(szKey, iValue, args)
				if bDetails:
						if iValue > 0:
								szValue = u"+%d" % iValue
						else:
								szValue = u"-%d" % -iValue
						szText = CyTranslator().getText(szKey, (szValue,) + args)
						# PAE 7.23 ohne Feind vor der Stadt grau, zaehlt dann nicht
						if not bThreat:
								szText = CyTranslator().changeTextColor(szText, gc.getInfoTypeForString("COLOR_GREY"))
						lLines.append(szText)

		def addMinus(szKey, iValue, args=()):
				addLog(szKey, iValue, args)
				if bDetails and iValue != 0:
						lLines.append(CyTranslator().changeTextColor(CyTranslator().getText(szKey, (u"%+d" % iValue,) + args), gc.getInfoTypeForString("COLOR_RED")))

		iLoyalty = 50
		if bDetails:
				lLines.append(CyTranslator().getText("TXT_KEY_LOYALTY_BASE", ()))

		# --- Pluspunkte
		# PAE 7.23 Bevoelkerung statt Stadtstatus: je 1
		iPop = max(1, pCity.getPopulation())
		iValue = iPop
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_STATUS", iValue)

		# PAE 7.23 Wunder wie frueher, halber Wert: 10/18/24/28/30, Weltwunder und Nationalwunder getrennt, ohne Trait-Gebaeude
		iNumWWs = min(5, pCity.getNumWorldWonders())
		iNumNWs = pCity.getNumNationalWonders()
		if pCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_TRAIT_MARITIME_GLOBAL")) > 0:
				iNumNWs -= 1
		iNumNWs = max(0, min(5, iNumNWs))
		iValue = iNumWWs * (11 - iNumWWs) + iNumNWs * (11 - iNumNWs)
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_WONDERS", iValue)

		# PAE 7.23 Staatsreligion: eine Zeile, Plus wenn in der Stadt, sonst Abzug weiter unten
		# ohne Abzug bei Barbaren und Henotheismus, dann grau mit 0
		iStateReligion = pPlayer.getStateReligion()
		bStateReligion = iStateReligion != -1 and pCity.isHasReligion(iStateReligion)
		# PAE 7.24 Religionsabzuege erst ab der ersten gegruendeten Religion im Spiel
		bAnyReligion = False
		for iReligion in range(gc.getNumReligionInfos()):
				if gc.getGame().isReligionFounded(iReligion):
						bAnyReligion = True
						break
		bNoStateReligion = bAnyReligion and not bStateReligion and not bBarbarian and not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_HENOTHEISM"))
		if not bNoStateReligion:
				iValue = 0
				if bStateReligion:
						iValue = 10
				iLoyalty += iValue
				addPlus("TXT_KEY_LOYALTY_STATERELIGION", iValue)

		iValue = 0
		# PAE 7.23 10 statt 5
		if iStateReligion != -1 and pCity.isHolyCityByType(iStateReligion):
				iValue = 10
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_HOLYCITY", iValue)

		if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_PROTECTIVE")):
				iLoyalty += 20
				addPlus("TXT_KEY_LOYALTY_PROTECTIVE", 20)

		# PAE 7.24 einzige Stadt eines Volkes: plus 50
		if not bBarbarian and pPlayer.getNumCities() == 1:
				iLoyalty += 50
				addPlus("TXT_KEY_LOYALTY_ONLY_CITY", 50)

		if pCity.isCapital():
				iLoyalty += 20
				addPlus("TXT_KEY_LOYALTY_CAPITAL", 20)
		else:
				iValue = 0
				if pCity.isConnectedToCapital(iOwner):
						iValue = 10
				iLoyalty += iValue
				addPlus("TXT_KEY_LOYALTY_CONNECTED", iValue)

		# PAE 7.23 Praefektur zaehlt wie Provinzpalast, Hauptstadt ohne Statthalter-Zeile
		if not pCity.isCapital():
				iValue = 0
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")) or pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PRAEFECTUR")):
						iValue = 10
				iLoyalty += iValue
				addPlus("TXT_KEY_LOYALTY_GOVERNOR", iValue)

		iValue = 0
		if pCity.getOriginalOwner() == iOwner:
				iValue = 10
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_FOUNDER", iValue)

		iPromoLoyal = gc.getInfoTypeForString("PROMOTION_LOYALITAT")
		iUnits = 0
		iLoyalUnits = 0
		for iUnit in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(iUnit)
				if pLoopUnit.getOwner() == iOwner and pLoopUnit.canDefend(pPlot):
						iUnits += 1
						if pLoopUnit.isHasPromotion(iPromoLoyal):
								iLoyalUnits += 1
		# PAE 7.23 hoechstens so viel wie Einwohner
		iValue = min(iPop, iUnits + iLoyalUnits)
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_GARRISON", iValue, (iUnits, iLoyalUnits))

		# PAE 7.23 Gebaeude fuer Recht, Mitsprache und Herrschaft je 3, Befestigungen zaehlen nur beim Schutz unter Belagerung
		iFortifications = getLoyaltyFortifications(pCity)
		lNames = getLoyaltyBuildingNames(pCity)
		iValue = len(lNames) * 3
		iLoyalty += iValue
		addPlus("TXT_KEY_LOYALTY_BUILDINGS", iValue)
		# PAE 7.23 gebaute Gebaeude in Klammern dahinter
		if bDetails and lNames:
				lLines[-1] += u" (" + u", ".join(lNames) + u")"

		# PAE 7.23 Ueberschuss zaehlt: Zufriedenheit und Gesundheit je 1, Nahrung die Haelfte. Mangel weiter unten: Buerger je 5, Nahrung doppelt
		iHappy = pCity.happyLevel() - pCity.unhappyLevel(0)
		if iHappy >= 0:
				iLoyalty += iHappy
				addPlus("TXT_KEY_LOYALTY_HAPPY", iHappy)

		iHealth = pCity.goodHealth() - pCity.badHealth(False)
		if iHealth >= 0:
				iLoyalty += iHealth
				addPlus("TXT_KEY_LOYALTY_HEALTHY", iHealth)

		iFood = pCity.foodDifference(True)
		# PAE 7.24 Bau mit Nahrung zaehlt nicht als fehlender Ueberschuss, die DLL meldet dabei hoechstens 0
		if iFood == 0 and pCity.isFoodProduction() and not pCity.isDisorder():
				iFood = max(0, pCity.getYieldRate(YieldTypes.YIELD_FOOD) - pCity.foodConsumption(False, 0))
		if iFood >= 0:
				# PAE 7.23 je Nahrung 1, max 10
				iValue = min(10, iFood)
				iLoyalty += iValue
				addPlus("TXT_KEY_LOYALTY_FOOD_SURPLUS", iValue, (iFood,))
		# PAE 7.24 Zuwendung nach Zahlung im Aufstands-Popup, klingt je Runde um 2 ab, Zeile nur wenn vorhanden
		iValue = getLoyaltyTemp(pCity, "lg")
		if iValue > 0:
				iLoyalty += iValue
				addPlus("TXT_KEY_LOYALTY_GIFT", iValue)
		iNumPlusLines = len(lLines)

		# --- weiche Abzuege, nur Zeilen wenn vorhanden (rot)
		# PAE 7.24 Unzufriedene je 10, Ungesunde je 5, mit Option Seth je 5 mehr, vorher beide je 5
		iSeth = 0
		if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_PAE_SETH):
				iSeth = 5
		if iHappy < 0:
				iValue = iHappy * (10 + iSeth)
				iLoyalty += iValue
				addMinus("TXT_KEY_LOYALTY_UNHAPPY", iValue, (-iHappy,))

		if iHealth < 0:
				iValue = iHealth * (5 + iSeth)
				iLoyalty += iValue
				addMinus("TXT_KEY_LOYALTY_UNHEALTHY", iValue, (-iHealth,))

		iTax = pPlayer.getCommercePercent(CommerceTypes.COMMERCE_GOLD)
		iValue = 0
		# PAE 7.24 je Prozent ueber der Steuergrenze der Staatsform 1, Grenze 50 oder 75, vorher je 2 Prozent ueber 50
		if not bBarbarian:
				iValue = -max(0, iTax - getTaxesLimit(pPlayer))
		iLoyalty += iValue
		addMinus("TXT_KEY_LOYALTY_TAXES", iValue, (iTax,))

		# PAE 7.23 Feldkultur wie im Nationalitaetsbalken, Feld ganz ohne Kultur zaehlt nicht als fremd
		iForeign = 0
		if pCity.plot().countTotalCulture() > 0:
				iForeign = 100 - pCity.plot().calculateCulturePercent(iOwner)
				# PAE 7.24 Barbarenkultur zaehlt nicht als fremd
				if not bBarbarian:
						iForeign -= pCity.plot().calculateCulturePercent(gc.getBARBARIAN_PLAYER())
				iForeign = max(0, iForeign)
		# PAE 7.23 max 50 statt 25
		iValue = -min(50, iForeign / 2)
		iLoyalty += iValue
		addMinus("TXT_KEY_LOYALTY_CULTURE", iValue, (iForeign,))

		# PAE 7.23 keine Staatsreligion in der Stadt, auch wenn keine gewaehlt ist
		if bNoStateReligion:
				iLoyalty -= 10
				addMinus("TXT_KEY_LOYALTY_NO_STATERELIGION", -10)

		# PAE 7.23 eine Zeile: ganz ohne Religion -10, sonst je fremder Religion -10
		iAll = 0
		iNum = 0
		for iReligion in range(gc.getNumReligionInfos()):
				if pCity.isHasReligion(iReligion):
						iAll += 1
						if iReligion != iStateReligion:
								iNum += 1
		if iAll == 0 and bAnyReligion:
				iLoyalty -= 10
				addMinus("TXT_KEY_LOYALTY_NO_RELIGION", -10)
		elif iAll > 0:
				iValue = -(iNum * 10)
				iLoyalty += iValue
				addMinus("TXT_KEY_LOYALTY_RELIGIONS", iValue, (iNum,))

		if iFood < 0:
				iLoyalty += iFood * 2
				addMinus("TXT_KEY_LOYALTY_FOOD", iFood * 2, (-iFood,))

		# PAE 7.23 Entfernung zum naechsten Regierungssitz: Palast, Provinzpalast oder Praefektur, je Feld 1, max 50
		iValue = 0
		iDistance = 0
		if not pCity.isGovernmentCenter():
				iDistance = getGovCenterDistance(pCity)
				iValue = -min(50, iDistance)
		iLoyalty += iValue
		addMinus("TXT_KEY_LOYALTY_DISTANCE", iValue, (iDistance,))

		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
				iLoyalty -= 25
				addMinus("TXT_KEY_LOYALTY_CIVILWAR", -25)
		if pPlayer.isAnarchy() and not bBarbarian:
				iLoyalty -= 25
				addMinus("TXT_KEY_LOYALTY_ANARCHY", -25)
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_FIRE")):
				iLoyalty -= 10
				addMinus("TXT_KEY_LOYALTY_FIRE", -10)
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PLAGUE")):
				iLoyalty -= 10
				addMinus("TXT_KEY_LOYALTY_PLAGUE", -10)
		# PAE 7.24 Trauer um einen General, klingt je Runde um 2 ab
		iValue = getLoyaltyTemp(pCity, "lu")
		if iValue < 0:
				iLoyalty += iValue
				addMinus("TXT_KEY_LOYALTY_UNREST", iValue)

		# --- harte Abzuege: immer anzeigen, nur mit Feind vor der Stadt rechnen
		iEnemyStr, iOwnStr, iStrongest, bCanEnter, iEnemyUnits = getLoyaltySiege(pCity)
		bThreat = iEnemyStr > 0
		if bDetails:
				# PAE 7.23 Trennstrich zwischen Pluspunkten und Abzuegen, nur wenn es Abzuege gibt
				if len(lLines) > iNumPlusLines:
						lLines.insert(iNumPlusLines, u"=======================")
				szText = u"----- " + CyTranslator().getText("TXT_KEY_LOYALTY_SIEGE_ON", ()) + u" -----"
				if not bThreat:
						szText = CyTranslator().changeTextColor(szText, gc.getInfoTypeForString("COLOR_GREY"))
				lLines.append(szText)

		# PAE 7.23 mit Befestigung zaehlt nur ihr Zustand, intakte Palisade = 100 Prozent, ohne Befestigung fix -25
		iDefense = 0
		if iFortifications > 0:
				if not pCity.isOccupation():
						iMaxDamage = max(1, gc.getDefineINT("MAX_CITY_DEFENSE_DAMAGE"))
						iDefense = min(100, max(0, 100 * (iMaxDamage - pCity.getDefenseDamage()) / iMaxDamage))
				iValue = -((100 - iDefense) / 2)
		else:
				iValue = -25
		if bThreat:
				iLoyalty += iValue
		addSiege("TXT_KEY_LOYALTY_PROTECTION", iValue, (iDefense,))

		# PAE 7.23 Uebermacht in beide Richtungen: Feind staerker = Abzug, Garnison staerker = Bonus, je 10 Prozent 1, max 50
		iSuperiority = 0
		iValue = 0
		if bThreat:
				if iOwnStr > iEnemyStr:
						iSuperiority = (iOwnStr * 100 / iEnemyStr) - 100
						iValue = min(50, iSuperiority / 10)
				elif iOwnStr > 0:
						iSuperiority = (iEnemyStr * 100 / iOwnStr) - 100
						iValue = -min(50, iSuperiority / 10)
				else:
						iSuperiority = 999
						iValue = -50
				iLoyalty += iValue
		addSiege("TXT_KEY_LOYALTY_SUPERIORITY", iValue, (iSuperiority,))

		iWarSuccess = 0
		iValue = 0
		# PAE 7.23 nicht bei Barbaren, weder als Besitzer noch als Feind: ohne Frieden waechst der Wert ewig
		if bThreat and iStrongest != -1 and not bBarbarian and iStrongest != gc.getBARBARIAN_PLAYER():
				iOwnTeam = pPlayer.getTeam()
				iEnemyTeam = gc.getPlayer(iStrongest).getTeam()
				# PAE 7.23 Vorsprung in beide Richtungen: Feind fuehrt = Abzug, wir fuehren = Bonus, je 5 Punkte 1, max 20
				iDiff = gc.getTeam(iOwnTeam).AI_getWarSuccess(iEnemyTeam) - gc.getTeam(iEnemyTeam).AI_getWarSuccess(iOwnTeam)
				iWarSuccess = abs(iDiff)
				iValue = min(20, iWarSuccess / 5)
				if iDiff < 0:
						iValue = -iValue
				iLoyalty += iValue
		addSiege("TXT_KEY_LOYALTY_WARSUCCESS", iValue, (iWarSuccess,))

		if lLog is not None:
				if not bThreat:
						lLog.append("kein Feind daneben, PROTECTION zaehlt nicht")
				lLog.append("Summe %d" % iLoyalty)
				lLog.append("Pop %d, Feinde %d mit Staerke %.1f, Verteidiger %d mit Staerke %.1f" % (iPop, iEnemyUnits, iEnemyStr / 100.0, iUnits, iOwnStr / 100.0))
		iLoyalty = max(0, iLoyalty)
		if bDetails:
				lLines.append(u"=======================")
				if iLoyalty < 50:
						iColor = gc.getInfoTypeForString("COLOR_PLAYER_LIGHT_ORANGE_TEXT")
				else:
						iColor = gc.getInfoTypeForString("COLOR_GREEN")
				lLines.append(CyTranslator().changeTextColor(CyTranslator().getText("TXT_KEY_LOYALTY_TOTAL", (iLoyalty,)), iColor))
				iChance = getCityRenegadeChance(pCity, iLoyalty)
				if iChance > 0:
						lLines.append(CyTranslator().changeTextColor(CyTranslator().getText("TXT_KEY_LOYALTY_CHANCE", (iChance,)), gc.getInfoTypeForString("COLOR_RED")))
				iChance = getLoyaltyCivilWarChance(pCity, iLoyalty, bThreat)
				if iChance > 0:
						lLines.append(CyTranslator().changeTextColor(CyTranslator().getText("TXT_KEY_LOYALTY_CIVILWAR_CHANCE", (iChance,)), gc.getInfoTypeForString("COLOR_RED")))
		if not bThreat:
				iStrongest = -1
		return iLoyalty, iStrongest, bCanEnter, lLines


# PAE 7.23 Gebaeude mit +1 Loyalitaet
LLoyaltyBuildings = [
		"BUILDING_COURTHOUSE", "BUILDING_COURTHOUSE_GREEK", "BUILDING_JURTE",
		"BUILDING_COURTHOUSE_CHRISTEN", "BUILDING_COURTHOUSE_JUDEN", "BUILDING_COURTHOUSE_ISLAM",
		"BUILDING_VERSAMMLUNG", "BUILDING_VERSAMMLUNG_GREEK", "BUILDING_VERSAMMLUNG_SPARTA", "BUILDING_VERSAMMLUNG_MESO",
		"BUILDING_VERSAMMLUNG_ROME", "BUILDING_THING", "BUILDING_VERSAMMLUNG_ARABIA",
		"BUILDING_ROMAN_FORUM", "BUILDING_AGORA", "BUILDING_THEATER", "BUILDING_GREEK_ODEON",
		"BUILDING_SIEGESSTELE", "BUILDING_SIEGESTEMPEL", "BUILDING_SIEGESSTATUE", "BUILDING_SIEGESSAEULE", "BUILDING_TRIUMPH",
		"BUILDING_PUBLIC_EXECUTION"
]


def getLoyaltyCivilWarChance(pCity, iLoyalty, bThreat):
		# PAE 7.23 Buergerkrieg nur ohne Feind vor der Stadt und ohne laufenden Buergerkrieg
		# PAE 7.24 erst unter 25 Prozent, Chance 25 minus Loyalitaet, vorher unter 50 mit doppelter Differenz
		if bThreat or iLoyalty >= 25:
				return 0
		if pCity.getOwner() == gc.getBARBARIAN_PLAYER():
				return 0
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
				return 0
		# PAE 7.23 Garnison haelt die Stadt: so viele Einheiten wie Einwohner, Hauptstadt und Provinzpalast doppelt,
		# gleiche Bedingung wie das Ende in doCheckCivilWar (Fortriu brach 20 mal aus und endete jedes Mal sofort)
		if isCivilWarHeldByGarrison(pCity):
				return 0
		return 25 - iLoyalty


# PAE 7.24 voruebergehende Loyalitaet im ScriptData der Stadt: lu = Trauer um einen General, lg = Zuwendung nach Zahlung im Aufstand
# beide klingen je Runde um 2 Richtung 0 ab, bei 0 wird der Schluessel geloescht
def getLoyaltyTemp(pCity, szKey):
		return int(CvUtil.getScriptData(pCity, [szKey], 0))


def changeLoyaltyTemp(pCity, szKey, iChange):
		iValue = getLoyaltyTemp(pCity, szKey) + iChange
		if szKey == "lu":
				iValue = max(-100, min(0, iValue))
		else:
				iValue = max(0, min(100, iValue))
		if iValue == 0:
				if CvUtil.getScriptData(pCity, [szKey], 0):
						CvUtil.removeScriptData(pCity, szKey)
		else:
				CvUtil.addScriptData(pCity, szKey, iValue)


# PAE 7.24 Tod eines Generals: Trauer auf -50 setzen, ein weiterer Tod stapelt nicht
def setLoyaltyMourning(pCity):
		iValue = getLoyaltyTemp(pCity, "lu")
		if iValue > -50:
				changeLoyaltyTemp(pCity, "lu", -50 - iValue)


def doLoyaltyTempDecay(pCity):
		for szKey in ("lu", "lg"):
				iValue = getLoyaltyTemp(pCity, szKey)
				if iValue > 0:
						changeLoyaltyTemp(pCity, szKey, -2)
				elif iValue < 0:
						changeLoyaltyTemp(pCity, szKey, 2)


def getRevoltGold(pCity):
		return int(pCity.getPopulation() * (1 + gc.getPlayer(pCity.getOwner()).getCurrentEra()))


# PAE 7.24 Aufstand aus der Loyalitaet ersetzt die alten Aufstandswuerfe in doTurnCityRevolt
# trifft der Wurf, kann sich der Besitzer freikaufen, Mensch per Popup 675, KI zahlt zu 75 Prozent
def doLoyaltyRevolt(pCity, iLoyalty, iChance):
		if isLastCity(pCity):
				return
		if CvUtil.myRandom(100, "doLoyaltyRevolt") >= iChance:
				return
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iGold = getRevoltGold(pCity)
		if pPlayer.isHuman():
				szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_REVOLT_LOYALTY", (pCity.getName(), iLoyalty))
				CyInterface().addMessage(iPlayer, True, 10, szText, "AS2D_REVOLTSTART", 2,
						"Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(szText)
				popupInfo.setData1(iPlayer)
				popupInfo.setData2(pCity.getID())
				popupInfo.setData3(iLoyalty)
				popupInfo.setOnClickedPythonCallback("popupRevoltPayment")
				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_1", (iGold * 2,)), "")
				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_2", (iGold,)), "")
				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_REVOLT_CANCEL", ()), "")
				popupInfo.addPopup(iPlayer)
		else:
				# KI zahlt zu 75 Prozent, wenn das Gold reicht, lieber doppelt
				iButton = 2
				if CvUtil.myRandom(100, "doLoyaltyRevolt KI") < 75:
						if pPlayer.getGold() >= iGold * 2:
								iButton = 0
						elif pPlayer.getGold() >= iGold:
								iButton = 1
				doRevoltPayment(pCity, iButton, iLoyalty)


# PAE 7.24 Freikaufen: doppelt = Zuwendung 20 und Restgefahr 10 Prozent, einfach = Zuwendung 10 und 50 Prozent, nichts = Buergerkrieg
def doRevoltPayment(pCity, iButton, iLoyalty):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iGold = getRevoltGold(pCity)
		iChance = 100
		iPaid = 0
		iGift = 0
		if iButton == 0 and pPlayer.getGold() >= iGold * 2:
				iPaid = iGold * 2
				iGift = 20
				iChance = 10
		elif iButton == 1 and pPlayer.getGold() >= iGold:
				iPaid = iGold
				iGift = 10
				iChance = 50
		if iPaid > 0:
				pPlayer.changeGold(-iPaid)
				changeLoyaltyTemp(pCity, "lg", iGift)
		szReason = "Aufstand bei Loyalitaet %d, %d Gold bezahlt, Zuwendung %d, Restgefahr %d" % (iLoyalty, iPaid, iGift, iChance)
		if CvUtil.myRandom(100, "doRevoltPayment") < iChance:
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_REVOLT_DONE_1", (pCity.getName(),)), None, 2, None,
								ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				doStartCivilWar(pCity, 100, szReason)
		else:
				logCivilWar(pCity, 2, "kein Ausbruch, " + szReason)
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_REVOLT_DONE_2", (pCity.getName(),)), None, 2, None,
								ColorTypes(8), pCity.getX(), pCity.getY(), True, True)


def isCivilWarHeldByGarrison(pCity):
		# PAE 7.23 zaehlt wie doCivilWarHarmUnits, ohne Schaden
		iPlayer = pCity.getOwner()
		pPlot = pCity.plot()
		iUnits = 0
		for i in range(pPlot.getNumUnits()):
				pUnit = pPlot.getUnit(i)
				if pUnit.getOwner() == iPlayer and pUnit.isMilitaryHappiness():
						iUnits += 1
		if pCity.isCapital() or pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
				iUnits *= 2
		return iUnits > 0 and pCity.getPopulation() <= iUnits


def getCityCivilWarChance(pCity):
		# PAE 7.23 fuer Anzeige und Rundenwurf
		iLoyalty, iStrongest, bCanEnter, lLines = getLoyalty(pCity)
		return iLoyalty, getLoyaltyCivilWarChance(pCity, iLoyalty, iStrongest != -1)


def doLoyaltyCivilWarCheck(iPlayer):
		# PAE 7.23 zu Rundenbeginn des Besitzers nach der Kapitulation
		pPlayer = gc.getPlayer(iPlayer)
		lCities = []
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone():
						lCities.append(loopCity.getID())
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		for iCity in lCities:
				pCity = pPlayer.getCity(iCity)
				if pCity is None or pCity.isNone():
						continue
				# PAE 7.24 voruebergehende Loyalitaet klingt ab
				doLoyaltyTempDecay(pCity)
				iLoyalty, iChance = getCityCivilWarChance(pCity)
				if iChance > 0:
						doLoyaltyRevolt(pCity, iLoyalty, iChance)


def isRenegadeRazeAllowed(pCity):
		# PAE 7.23 Option keine Staedte schleifen: Ueberlaufen und Kapitulation gelten, nur ohne Schleifen-Button
		# PAE 7.24 Option Staedte mit Weltwunder nicht abreissbar
		if pCity is not None and not pCity.isNone() and pCity.isWonderRazeProtected():
				return False
		return not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_CITY_RAZING)


def getLoyaltyRenegadeChance(iLoyalty):
		# Ueberlaufen und Kapitulation: erst unter 50 Prozent, geviertelt, hoechstens 12
		if iLoyalty >= 50:
				return 0
		return (50 - iLoyalty) / 4


def isLastCity(pCity):
		# PAE 7.23 die letzte Stadt eines Volkes laeuft nicht ueber und kapituliert nicht
		return pCity.getOwner() != gc.getBARBARIAN_PLAYER() and gc.getPlayer(pCity.getOwner()).getNumCities() <= 1


def getCityRenegadeChance(pCity, iLoyalty):
		if isLastCity(pCity):
				return 0
		return getLoyaltyRenegadeChance(iLoyalty)


def getLoyaltyLog(pCity):
		# PAE 7.23 alle Einzelwerte ungleich 0 fuer das KI-Log
		lLog = ["Start 50"]
		getLoyalty(pCity, False, lLog)
		return ", ".join(lLog)


def getLoyaltyHelp(pCity):
		# Mouseover des Loyalitaetsbalkens
		return u"\n".join(getLoyalty(pCity, True)[3])


def doCityChangesOwner(pCity, iNewOwner, LoserUnit, szAILog):
		# PAE 7.23 gemeinsame Folgen von Ueberlaufen und Kapitulation: Gold, Stadtwechsel, Popup
		iOldOwner = pCity.getOwner()
		pOldPlayer = gc.getPlayer(iOldOwner)
		pNewPlayer = gc.getPlayer(iNewOwner)
		iX = pCity.getX()
		iY = pCity.getY()
		bCapitulation = LoserUnit is None
		szCity = pCity.getName()
		szLoyaltyLog = getLoyaltyLog(pCity)

		# Goldvergabe
		if pOldPlayer.getNumCities() > 0:
				iGold = int(pOldPlayer.getGold() / pOldPlayer.getNumCities())
				pOldPlayer.changeGold(-iGold)
				pNewPlayer.changeGold(iGold)
				if pNewPlayer.isHuman():
						CyInterface().addMessage(iNewOwner, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GOLD_1", ("", iGold)), None, 2, None, ColorTypes(8), 0, 0, False, False)
				if pOldPlayer.isHuman():
						CyInterface().addMessage(iOldOwner, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GOLD_2", ("", iGold)), None, 2, None, ColorTypes(7), 0, 0, False, False)

		szCiv = gc.getCivilizationInfo(pOldPlayer.getCivilizationType()).getType().replace("CIVILIZATION_", "")
		gc.getGame().logAIDecision(1, "%s/P%d %s: %s geht an P%d | %s" % (szCiv, iOldOwner, szAILog, szCity.encode("latin-1", "replace"), iNewOwner, szLoyaltyLog))

		doRenegadeCity(pCity, iNewOwner, LoserUnit)

		pAcquiredCity = CyMap().plot(iX, iY).getPlotCity()
		if pAcquiredCity is None or pAcquiredCity.isNone():
				return

		if pNewPlayer.isHuman():
				if iNewOwner == gc.getGame().getActivePlayer():
						CyAudioGame().Play2DSound('AS2D_REVOLTSTART')
				# Textvarianten vorher ziehen, damit Erkunden das gleiche Popup lokal neu zeigen kann; Meldung 0 = Kapitulation
				iRandText = 1 + CvUtil.myRandom(5, "TXT_KEY_MESSAGE_CITY_RENEGADE_1_")
				if bCapitulation:
						iRandText = 0
				iRandKeep = 1 + CvUtil.myRandom(5, "TXT_KEY_POPUP_RENEGADE_CITY_KEEP_")
				iRandRaze = 1 + CvUtil.myRandom(5, "TXT_KEY_POPUP_RENEGADE_CITY_RAZE_")
				showRenegadeCityPopup(pAcquiredCity.getOwner(), pAcquiredCity.getID(), iOldOwner, iRandText * 100 + iRandKeep * 10 + iRandRaze)
		elif not pNewPlayer.isBarbarian():
				# 7.23 KI entscheidet erst in ihrer naechsten Runde ueber das Schleifen, hier kann der Kampf um die Stadt noch laufen
				CvUtil.addScriptData(pAcquiredCity, "rz", 1)

		if pOldPlayer.isHuman():
				if iOldOwner == gc.getGame().getActivePlayer():
						CyAudioGame().Play2DSound('AS2D_REVOLTSTART')
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
				if bCapitulation:
						popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_CITY_CAPITULATION_2", (pAcquiredCity.getName(), )))
				else:
						iRand = 1 + CvUtil.myRandom(5, "TXT_KEY_MESSAGE_CITY_RENEGADE_2_")
						popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_CITY_RENEGADE_2_"+str(iRand), (pAcquiredCity.getName(), )))
				popupInfo.addPopup(iOldOwner)


# 7.23 uebergelaufene Stadt schleifen: ganze POP als Sklaven, Beutegold wie beim Versklaven, fuer Popup und KI
def doRazeRenegadeCity(pCity, pPlayer):
		iNewPop, iBeute, iSlaves = getRenegadeLoot(pCity.getPopulation())
		for _ in range(iBeute):
				CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GOLDKARREN"), pCity.plot(), pPlayer)
		for _ in range(iSlaves):
				CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_SLAVE"), pCity.plot(), pPlayer)
		pPlayer.disband(pCity)


# 7.23 KI: zuletzt uebergelaufene Staedte mit schlechter Lage schleifen, wenn daneben ein deutlich besserer Platz liegt
def doRazeBadSiteCheck(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		if pPlayer.isHuman() or pPlayer.isBarbarian():
				return
		lCities = []
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone() and CvUtil.getScriptData(loopCity, ["rz"], 0):
						lCities.append(loopCity.getID())
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		for iCity in lCities:
				pCity = pPlayer.getCity(iCity)
				if pCity is None or pCity.isNone():
						continue
				CvUtil.removeScriptData(pCity, "rz")
				if pPlayer.AI_isRazeForBetterSite(pCity):
						doRazeRenegadeCity(pCity, pPlayer)


# PAE 7.24 Hinweis je Runde bei Feind vor der Stadt und Loyalitaet unter 50, je 10 Prozent ein Text, fuer Besitzer und staerksten Angreifer
def doCapitulationWarning(pCity, iEnemy, iLoyalty, iChance, lSoundPlayed):
		iLevel = min(5, max(1, 5 - iLoyalty / 10))
		for iPlayer, szSide, iColor in ((pCity.getOwner(), "OWNER", 7), (iEnemy, "ENEMY", 8)):
				if iPlayer == -1 or not gc.getPlayer(iPlayer).isHuman():
						continue
				# Geraeusch nur einmal, auch bei mehreren Staedten
				szSound = None
				if iPlayer not in lSoundPlayed:
						lSoundPlayed.append(iPlayer)
						szSound = "AS2D_CITY_REVOLT"
				szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNREST_%s_%d" % (szSide, iLevel), (pCity.getName(), iChance))
				CyInterface().addMessage(iPlayer, True, 10, szText, szSound, 2,
						"Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(iColor), pCity.getX(), pCity.getY(), True, True)


def isCapitulationAllowed(pCity):
		# PAE 7.24 Stadt faellt erst nach der ersten Warnung und einer eigenen Runde, kw 1 = gewarnt, 2 = Runde vorbei
		# frisch eroberte Staedte sind 5 Runden ohne Schutz
		if CvUtil.getScriptData(pCity, ["kw"], 0) > 1:
				return True
		iAcquired = pCity.getGameTurnAcquired()
		return iAcquired > pCity.getGameTurnFounded() and gc.getGame().getGameTurn() - iAcquired < 5


def doCapitulationCheck(iPlayer):
		# PAE 7.23 Kapitulation: zu Rundenbeginn des Besitzers, Feind vor der Stadt und Loyalitaet unter 50
		lSoundPlayed = []
		pPlayer = gc.getPlayer(iPlayer)
		lCities = []
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone():
						lCities.append(loopCity.getID())
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		for iCity in lCities:
				pCity = pPlayer.getCity(iCity)
				if pCity is None or pCity.isNone():
						continue
				iLoyalty, iStrongest, bCanEnter, lLines = getLoyalty(pCity)
				iEnemy = iStrongest
				# PAE 7.24 ka = Angreifer plus 1 aus der letzten Runde, fuer Angriffe vom Schiff ohne Feind auf dem Nachbarfeld
				iAttacker = CvUtil.getScriptData(pCity, ["ka"], 0) - 1
				if iAttacker >= 0:
						CvUtil.removeScriptData(pCity, "ka")
						if iEnemy == -1 and gc.getTeam(pPlayer.getTeam()).isAtWar(gc.getPlayer(iAttacker).getTeam()):
								iEnemy = iAttacker
				if iEnemy == -1 or iLoyalty >= 50 or isLastCity(pCity):
						# Gefahr vorbei, naechstes Mal wieder zuerst warnen
						if CvUtil.getScriptData(pCity, ["kw"], 0):
								CvUtil.removeScriptData(pCity, "kw")
						continue
				iChance = getCityRenegadeChance(pCity, iLoyalty)
				# laeuft im Einzelspieler am Ende der eigenen Runde, bei gleichzeitigen Runden am Anfang
				iWarned = CvUtil.getScriptData(pCity, ["kw"], 0)
				if iWarned < 2:
						CvUtil.addScriptData(pCity, "kw", iWarned + 1)
				if iStrongest != -1 and bCanEnter and iChance > 0 and isCapitulationAllowed(pCity):
						if CvUtil.myRandom(100, "City capitulation") < iChance:
								doCityChangesOwner(pCity, iStrongest, None, "KAPITULATION Loyalitaet %d Chance %d" % (iLoyalty, iChance))
								continue
				doCapitulationWarning(pCity, iEnemy, iLoyalty, iChance, lSoundPlayed)


def doRenegadeOnCombatResult(pLoser, pCity, iWinnerPlayer):
		# PAE 7.23 Ueberlaufen nach Loyalitaet: unter 50 Prozent Chance (50 - Loyalitaet) / 4 je gefallenem Verteidiger
		# gilt fuer alle Staedte, auch Hauptstadt, Barbaren und Protective (dort nur Pluspunkt), nicht fuer die letzte Stadt eines Volkes
		iLoyalty, iStrongest, bCanEnter, lLines = getLoyalty(pCity)
		iChance = getCityRenegadeChance(pCity, iLoyalty)
		if iChance <= 0:
				return False
		# PAE 7.24 vor der ersten Warnung kein Ueberlaufen, der Besitzer wird in doCapitulationCheck gewarnt
		if CvUtil.getScriptData(pCity, ["ka"], 0) != iWinnerPlayer + 1:
				CvUtil.addScriptData(pCity, "ka", iWinnerPlayer + 1)
		if not isCapitulationAllowed(pCity):
				return False
		if CvUtil.myRandom(100, "City renegades") < iChance:
				doCityChangesOwner(pCity, iWinnerPlayer, pLoser, "UEBERLAUFEN Loyalitaet %d Chance %d" % (iLoyalty, iChance))
				return True
		# Meldung an den Spieler
		if gc.getPlayer(iWinnerPlayer).isHuman():
				CyInterface().addMessage(iWinnerPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_RENEGADE_CHANCE", (pCity.getName(), iChance)), None, 2, None, ColorTypes(14), 0, 0, False, False)
		return False


# 7.23 Beute bei uebergelaufener Stadt: neue POP, Versklaven = verlorene POP als Sklaven und Beutegold, Schleifen = ganze POP als Sklaven und gleiches Beutegold
def getRenegadeLoot(iPop):
		if iPop > 2:
				iNewPop = int(iPop / 2)
		else:
				iNewPop = 1
		if iNewPop > iPop:
				iNewPop = iPop
		iEnslave = iPop - iNewPop
		iRaze = iPop
		return iNewPop, iEnslave, iRaze


# 7.23 Popup fuer die uebergelaufene Stadt, iFlags = Textvarianten Meldung*100 + Behalten*10 + Schleifen
def showRenegadeCityPopup(iWinnerPlayer, iCityID, iLoserPlayer, iFlags):
		pCity = gc.getPlayer(iWinnerPlayer).getCity(iCityID)
		if pCity is None or pCity.isNone():
				return
		iRandText = iFlags / 100
		iRandKeep = (iFlags / 10) % 10
		iRandRaze = iFlags % 10
		iPop = pCity.getPopulation()
		iNewPop, iEnslave, iRaze = getRenegadeLoot(iPop)
		popupInfo = CyPopupInfo()
		popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
		# PAE 7.23 Meldung 0 = Kapitulation
		if iRandText == 0:
				popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_CITY_CAPITULATION_1", (pCity.getName(), )))
		else:
				popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_CITY_RENEGADE_1_"+str(iRandText), (pCity.getName(), )))
		popupInfo.setData1(iWinnerPlayer)
		popupInfo.setData2(iCityID)
		popupInfo.setData3(iLoserPlayer)
		popupInfo.setFlags(iFlags)
		popupInfo.setOnClickedPythonCallback("popupRenegadeCity")  # EntryPoints/CvScreenInterface und CvGameUtils / 706
		# Button 0: Keep
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_KEEP_"+str(iRandKeep), ()) + u" " + CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_KEEP_INFO", ()),
					",Art/Interface/Buttons/Actions/FoundCity.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,1,4")
		# Button 1: Enslave
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_ENSLAVE_1", ()) + u" " + CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_ENSLAVE_INFO", (iPop, iNewPop, iEnslave, iEnslave)),
					",Art/Interface/Buttons/Civics/Slavery.dds,Art/Interface/Buttons/Civics_Civilizations_Religions_Atlas.dds,8,2")
		# Button 2: Raze, PAE 7.23 nicht mit GAMEOPTION_NO_CITY_RAZING (dann ist Stadteinsicht Button 2)
		if isRenegadeRazeAllowed(pCity):
				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_RAZE_"+str(iRandRaze), ()) + u" " + CyTranslator().getText("TXT_KEY_POPUP_RENEGADE_CITY_RAZE_INFO", (iRaze, iEnslave)),
					",Art/Interface/Buttons/Builds/BuildCityRuins.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,8,9")
		# Button 3: Stadt erst ansehen, nur lokal
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_CITY_WARNING_ANSWER3", ()), "Art/Interface/Buttons/Actions/Explore.dds")
		popupInfo.addPopup(iWinnerPlayer)


# ueberlaufende Stadt / City renegade
# When Unit gets attacked: LoserUnitID (must not get killed automatically) , no unit = None
def doRenegadeCity(pCity, iNewOwner, LoserUnit):
		if pCity is None or pCity.isNone():
				return
		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Renegae City New Owner",iNewOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pCity.getName(),iNewOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pCity.getName(),LoserUnit.getOwner())), None, 2, None, ColorTypes(10), 0, 0, False, False)

		if iNewOwner == -1:
				iNewOwner = gc.getBARBARIAN_PLAYER()
		if pCity.getOwner() == iNewOwner:
				return

		pNewOwner = gc.getPlayer(iNewOwner)
		
		iRebel = gc.getInfoTypeForString("UNIT_REBELL")
		iPartisan = gc.getInfoTypeForString("UNIT_FREEDOM_FIGHTER")
		lRebels = [iRebel, iPartisan]

		lTraitPromos = [gc.getInfoTypeForString("PROMOTION_TRAIT_AGGRESSIVE")]
		iPromoLoyal = gc.getInfoTypeForString("PROMOTION_LOYALITAT")

		iX = pCity.getX()
		iY = pCity.getY()
		pPlot = pCity.plot()
		iOldOwner = pCity.getOwner()

		# Einheiten auslesen bevor die Stadt ueberlaeuft
		UnitArray = []
		JumpArray = []

		# Kultur vorher entfernen (sonst CtD)
		pCity.setCulture(iNewOwner, 0, True)

		# Stadt wird überrannt
		if LoserUnit != None:
				# iLoserOwner = LoserUnit.getOwner()
				iLoserID = LoserUnit.getID()
		# Rebellion
		else:
				# iLoserOwner = -1
				iLoserID = -1

		iRange = pPlot.getNumUnits()
		for iUnit in range(iRange):
				pLoopUnit = pPlot.getUnit(iUnit)
				# Nicht die Einheit, die gerade gekillt wird killen, sonst Error
				if not pLoopUnit.isDead() and iLoserID != pLoopUnit.getID():
						if pLoopUnit.getCaptureUnitType(gc.getPlayer(iNewOwner).getCivilizationType()) != UnitTypes.NO_UNIT:
								continue
						# Freiheitskaempfer, Rebellen, Unsichtbare, Haendler rauswerfen
						if pLoopUnit.getUnitType() in lRebels or pLoopUnit.getInvisibleType() > -1 or pLoopUnit.getUnitType() in L.LTradeUnits:
								JumpArray.append(pLoopUnit)
						elif pLoopUnit.getOwner() == iOldOwner:
								# Einige Einheiten bleiben loyal und fliehen
								if pLoopUnit.isHasPromotion(iPromoLoyal):
										JumpArray.append(pLoopUnit)
								# die restlichen Einheiten desertieren Chance 8:10
								elif CvUtil.myRandom(10, "renCity1") < 8:
										if pLoopUnit.isCargo():
												#pLoopUnit.setTransportUnit(None)  # Fehlerquelle
												pLoopUnit.setXY(pPlot.getX(),pPlot.getY(),1,1,0)
										UnitArray.append(pLoopUnit)
								# else: Einheit kann sich noch aus dem Staub machen
								else:
										JumpArray.append(pLoopUnit)
						else:
								JumpArray.append(pLoopUnit)

		# Fremde Einheiten rauswerfen
		for pLoopUnit in JumpArray:
				pLoopUnit.jumpToNearestValidPlot()
		# auch diese Einheiten müssen temporär raus, sonst c++ error
		for pLoopUnit in UnitArray:
				pLoopUnit.jumpToNearestValidPlot()

		# Stadt laeuft automatisch ueber (CyCity pCity, BOOL bConquest, BOOL bTrade)
		pNewOwner.acquireCity(pCity, 0, 1)
		# Pointer pCity kaputt

		# Einheiten generieren
		for pLoopUnit in UnitArray:
				if pLoopUnit is None or pLoopUnit.isNone() or pLoopUnit.isDead():
						# TEST
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Test 1 - Unit none",iOldOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						continue

				iUnitType = pLoopUnit.getUnitType()
				# iUnitAIType = pLoopUnit.getUnitAIType() # Fehlerquelle
				iUnitAIType = -1
				iUnitCombatType = pLoopUnit.getUnitCombatType()

				# if gc.getUnitInfo(iUnitType).getUnitCaptureClassType() != -1:
				#  continue

				# UnitAIType -1 (NO_UNITAI) -> UNITAI_UNKNOWN = 0 , ATTACK = 4, City Defense = 10
				if iUnitAIType in [-1, 0]:
						if iUnitType == gc.getInfoTypeForString('UNIT_FREED_SLAVE'):
								iUnitAIType = 20  # UNITAI_ENGINEER
						elif iUnitType in [gc.getInfoTypeForString('UNIT_TRADE_MERCHANT'), gc.getInfoTypeForString('UNIT_TRADE_MERCHANTMAN')]:
								iUnitAIType = 19  # UNITAI_MERCHANT
						else:
								iUnitAIType = -1

				# Slaves will be freed, nur wenn dessen Besitzer neu ist
				if iUnitType == gc.getInfoTypeForString('UNIT_SLAVE'):
						iUnitType = gc.getInfoTypeForString('UNIT_FREED_SLAVE')
						NewUnit = pNewOwner.initUnit(iUnitType, iX, iY, UnitAITypes.UNITAI_ENGINEER, DirectionTypes.DIRECTION_SOUTH)
						PAE_Unit.copyName(NewUnit, iUnitType, pLoopUnit.getName())
				# Emigrant und dessen Kultur & Religion
				elif iUnitType == gc.getInfoTypeForString('UNIT_EMIGRANT'):
						NewUnit = pNewOwner.initUnit(iUnitType, iX, iY, UnitAITypes.UNITAI_SETTLE, DirectionTypes.DIRECTION_SOUTH)
						CvUtil.addScriptData(NewUnit, "p", iOldOwner)
						PAE_Unit.setUnitReligion(NewUnit)
						PAE_Unit.copyName(NewUnit, iUnitType, pLoopUnit.getName())
				elif iUnitType != -1:

						NewUnit = pNewOwner.initUnit(iUnitType, iX, iY, UnitAITypes(iUnitAIType), DirectionTypes.DIRECTION_SOUTH)
						PAE_Unit.copyName(NewUnit, iUnitType, pLoopUnit.getName())
						if iUnitCombatType != -1:

								#CvUtil.pyPrint('doRenegadeCity: PAE_City %s (%d/%d), Unit %s, ID: %d, isDead: %d' % (pCity.getName(),pCity.getX(),pCity.getY(),pLoopUnit.getName(),pLoopUnit.getID(), int(pLoopUnit.isDead())))

								PAE_Unit.initUnitFromUnit(pLoopUnit, NewUnit)
								NewUnit.setDamage(pLoopUnit.getDamage(), -1)
								# PAE V: Trait-Promotions
								# 1. Agg Promo weg
								# 2. Trait nur fuer Eigenbau: eroberte Einheiten sollen diese Trait-Promos nicht erhalten
								for iLoopPromo in lTraitPromos:
										NewUnit.setHasPromotion(iLoopPromo, False)

				# Nicht die Einheit, die gerade gekillt wird killen, sonst Error
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Loser ID",iLoserID)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pLoopUnit.getName(),pLoopUnit.getID())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				pLoopUnit.kill(True, -1)

		if iNewOwner == gc.getBARBARIAN_PLAYER():
				iPartisan = PAE_Barbaren.getPartisan(pNewOwner)
				pNewOwner.initUnit(iPartisan, iX, iY, UnitAITypes.UNITAI_CITY_DEFENSE, DirectionTypes.DIRECTION_SOUTH)
				iPartisan = PAE_Barbaren.getPartisan(pNewOwner)
				pNewOwner.initUnit(iPartisan, iX, iY, UnitAITypes.UNITAI_CITY_DEFENSE, DirectionTypes.DIRECTION_SOUTH)
				iPartisan = PAE_Barbaren.getPartisan(pNewOwner)
				pNewOwner.initUnit(iPartisan, iX, iY, UnitAITypes.UNITAI_CITY_COUNTER, DirectionTypes.DIRECTION_SOUTH)

		# Nochmaliger Check: Fremde Einheiten rauswerfen
		for iUnit in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(iUnit)
				# Nicht die Einheit, die gerade gekillt wird killen, sonst Error
				# ggf. check ob die Einheit sich dort aufhalten kann weil OG mit alt und neu?
				if not pLoopUnit.isDead() and pLoopUnit.getOwner() != iNewOwner and iLoserID != pLoopUnit.getID():
						#if pLoopUnit.getOwner() == gc.getBARBARIAN_PLAYER(): pLoopUnit.kill(True, -1)
						# else:
						pLoopUnit.jumpToNearestValidPlot()

		# Pointer anpassen
		if pPlot.isCity():
				pCity = pPlot.getPlotCity()
				if pCity and not pCity.isNone():
						# Kultur auslesen
						iCulture = pCity.getCulture(iOldOwner)
						# Kultur regenerieren - funkt net
						if iCulture > 0:
								pCity.changeCulture(iNewOwner, iCulture, True)

						# Stadtgroesse kontrollieren
						iPop = pCity.getPopulation()
						if iPop < 1:
								pCity.setPopulation(1)

						# Kolonie/Provinz checken
						doCheckCityState(pCity)

		# Meldung an Spieler
		iOldTeam = gc.getPlayer(iOldOwner).getTeam()
		for iPlayer in range(gc.getMAX_PLAYERS()):
				if iPlayer != iNewOwner:
						pPlayer = gc.getPlayer(iPlayer)
						if pPlayer.isAlive() and pPlayer.isHuman():
								iTeam = pPlayer.getTeam()
								if gc.getTeam(iTeam).isHasMet(iOldTeam):
										button = getCityStatus(pCity, -1, -1, True)
										# Rebellion oder Belagerung
										if iLoserID == -1:
												text = "TXT_KEY_MESSAGE_RENEGADE_CITY_A"
										else:
												iRand = CvUtil.myRandom(5, "renCityMessageSiege") + 1
												text = "TXT_KEY_MESSAGE_RENEGADE_CITY_B_" + str(iRand)
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText(text, (pCity.getName(), gc.getPlayer(iOldOwner).getCivilizationDescription(0), pNewOwner.getCivilizationShortDescription(0))), "", 0, button, ColorTypes(10), iX, iY, True, True)

		# 7.19.2 Popup fuer den bisherigen Besitzer bei Rebellion, Kampf hat eigenes Popup
		if iLoserID == -1 and gc.getPlayer(iOldOwner).isHuman():
				if iOldOwner == gc.getGame().getActivePlayer():
						CyAudioGame().Play2DSound('AS2D_REVOLTSTART')
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
				popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_RENEGADE_CITY_A", (pCity.getName(), gc.getPlayer(iOldOwner).getCivilizationDescription(0), pNewOwner.getCivilizationShortDescription(0))))
				popupInfo.addPopup(iOldOwner)

# PAE 7.24 Provinzstatthalter stellt einen Versorger bereit
# bFood: auch den Nahrungsvorrat pruefen, Mindestvorrat = eine Getreidelieferung
def canGovernorWagon(pCity, bFood=True):
		if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
				return False
		pTeam = gc.getTeam(gc.getPlayer(pCity.getOwner()).getTeam())
		if not pTeam.isHasTech(gc.getUnitInfo(gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")).getPrereqAndTech()):
				return False
		# ab dieser Technologie gibt es keine Auftraege an den Statthalter mehr
		if pTeam.isHasTech(gc.getInfoTypeForString("TECH_POLYARCHY")):
				return False
		if bFood and pCity.getFood() < PAE_Unit.getUnitSupplyFood():
				return False
		return True


# PAE 7.24 halber Nahrungsvorrat gegen einen vollen Versorger, liefert die bezahlte Nahrung
def doGovernorWagon(pCity):
		iFood = pCity.getFood() / 2
		pCity.changeFood(-iFood)
		pUnit = gc.getPlayer(pCity.getOwner()).initUnit(gc.getInfoTypeForString("UNIT_SUPPLY_WAGON"), pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
		PAE_Unit.initSupply(pUnit)
		pUnit.setImmobileTimer(1)
		return iFood


# PAE 7.24 KI: belagerte Provinzstadt ohne Versorger im Engpass
# Engpass: Versorgungslimit ueberschritten, Nahrung geht zurueck oder mindestens ein Drittel der Truppen verletzt
def AI_doGovernorWagon(pCity, iPlayer):
		if iPlayer == gc.getBARBARIAN_PLAYER() or not canGovernorWagon(pCity):
				return
		iEnemyUnits = getLoyaltySiege(pCity)[4]
		if iEnemyUnits <= 0:
				return

		pPlot = pCity.plot()
		iWagon = gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")
		iTroops = 0
		iWounded = 0
		for i in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(i)
				if pLoopUnit.getOwner() != iPlayer:
						continue
				if pLoopUnit.getUnitType() == iWagon:
						return
				if pLoopUnit.isMilitaryHappiness():
						iTroops += 1
						if pLoopUnit.getDamage() > 0:
								iWounded += 1
		if iTroops <= 0:
				return

		iLimit, iUnits = getSupplyStatus(pCity)
		iFoodDiff = pCity.foodDifference(True)
		if iUnits > iLimit:
				szReason = "Versorgungslimit ueberschritten"
		elif iFoodDiff < 0:
				szReason = "Nahrung geht zurueck"
		elif iWounded * 3 >= iTroops:
				szReason = "Verletzte heilen"
		else:
				return

		iFoodBefore = pCity.getFood()
		iFood = doGovernorWagon(pCity)
		szCiv = gc.getCivilizationInfo(gc.getPlayer(iPlayer).getCivilizationType()).getType().replace("CIVILIZATION_", "")
		gc.getGame().logAIDecision(1, "%s/P%d STATTHALTER %s stellt Versorger bereit: %s | Nahrungslager %d minus %d, Nahrung je Runde %+d, Truppen %d von %d, verletzt %d, Feinde vor der Stadt %d" % (
				szCiv, iPlayer, pCity.getName().encode("latin-1", "replace"), szReason, iFoodBefore, iFood, iFoodDiff, iUnits, iLimit, iWounded, iEnemyUnits))


def AI_defendAndHire(pCity, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		pTeam = gc.getTeam(pPlayer.getTeam())
		pPlot = pCity.plot()
		iCiv = pPlayer.getCivilizationType()

		# Auf welchen Plots befinden sich gegnerische Einheiten
		if pPlot is not None and not pPlot.isNone():
				PlotArray = []
				iEnemyUnits = 0
				iRange = 1
				iX = pCity.getX()
				iY = pCity.getY()
				for x in range(-iRange, iRange+1):
						for y in range(-iRange, iRange+1):
								loopPlot = plotXY(iX, iY, x, y)
								if loopPlot is not None and not loopPlot.isNone():
										iNumUnits = loopPlot.getNumUnits()
										if iNumUnits >= 4:
												for i in range(iNumUnits):
														iOwner = loopPlot.getUnit(i).getOwner()
														if pTeam.isAtWar(gc.getPlayer(iOwner).getTeam()):
																if not loopPlot.getUnit(i).isInvisible(pPlayer.getTeam(), 0):
																		PlotArray.append(loopPlot)
																		iEnemyUnits += loopPlot.getNumUnits()
																		break
				# Stadteinheiten durchgehen
				if PlotArray:
						# Schleife fuer Stadteinheiten
						# Bombardement
						iNumUnits = pPlot.getNumUnits()
						for i in range(iNumUnits):
								pUnit = pPlot.getUnit(i)
								if pUnit.isRanged():
										if pUnit.getOwner() == iPlayer:
												if not pUnit.isMadeAttack() and pUnit.getImmobileTimer() <= 0:
														# getbestdefender -> getDamage
														BestDefender = []
														for plot in PlotArray:
																pBestDefender = plot.getBestDefender(-1, -1, pUnit, 1, 0, 0)
																BestDefender.append((pBestDefender.getDamage(), plot))
														# bestdefenderplot angreifen ->  pCityUnit.rangeStrike(x,y)
														BestDefender.sort()
														# Ab ca 50% Schaden aufhoeren
														if BestDefender[0][0] < 55:
																plot = BestDefender[0][1]
																pUnit.rangeStrike(plot.getX(), plot.getY())
														else:
																break

						# AI - Extern Unit support
						iCityUnits = pPlot.getNumUnits()
						iMaintainUnits = max(pCity.getYieldRate(0), 5) - iCityUnits
						# 1) Reservisten
						if iMaintainUnits > 0 and iCityUnits * 3 <= iEnemyUnits:
								iReservists = pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"))
								if iReservists > 0:
										# Einheiten definieren
										lResUnits = []
										# Schildtraeger fuer AI immer verfuegbar
										lResUnits.append(gc.getInfoTypeForString("UNIT_SCHILDTRAEGER"))
										# Auxiliars
										iUnit = gc.getCivilizationInfo(iCiv).getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AUXILIAR"))
										if iUnit == -1:
												iUnit = gc.getInfoTypeForString("UNIT_AUXILIAR")
										if pTeam.isHasTech(gc.getUnitInfo(iUnit).getPrereqAndTech()):
												lResUnits.append(iUnit)
										iUnit = gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE")
										if pTeam.isHasTech(gc.getUnitInfo(iUnit).getPrereqAndTech()) and pCity.hasBonus(gc.getInfoTypeForString("BONUS_HORSE")):
												lResUnits.append(iUnit)
										# Archer
										iUnit = gc.getCivilizationInfo(iCiv).getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_REFLEX_ARCHER"))
										if iUnit == -1:
												iUnit = gc.getInfoTypeForString("UNIT_REFLEX_ARCHER")
										if pCity.canTrain(iUnit, 0, 0):
												lResUnits.append(iUnit)
										else:
												lResUnits.append(gc.getInfoTypeForString("UNIT_ARCHER"))

										# PAE VI 6.2: special units
										iUnitX = -1
										# Griechen, Makedonen
										if iCiv in L.LGreeks or iCiv == gc.getInfoTypeForString("CIVILIZATION_MACEDONIA"):
												iUnitX = gc.getInfoTypeForString("UNIT_KLERUCHOI")
										# Kelten, Germanen, Iberer
										elif iCiv in L.LNorthern or iCiv == gc.getInfoTypeForString("CIVILIZATION_IBERER"):
												iUnitX = gc.getInfoTypeForString("UNIT_SOLDURII")
										# Rom, Etrusker
										elif iCiv == gc.getInfoTypeForString("CIVILIZATION_ROME") or iCiv == gc.getInfoTypeForString("CIVILIZATION_ETRUSCANS"):
												iUnitX = gc.getInfoTypeForString("UNIT_LEGION_EVOCAT")

										if iUnitX != -1:
												if pTeam.isHasTech(gc.getUnitInfo(iUnitX).getPrereqAndTech()):
														# nur die Spezialeinheiten mobilisieren, wenn wenig Reservisten angesiedelt sind
														if iReservists < 3:
																lResUnits = [iUnitX]
														else:
																lResUnits.append(iUnitX)

										while iReservists > 0 and iMaintainUnits > 0:
												# choose unit
												iRand = CvUtil.myRandom(len(lResUnits), "AIdefend")
												iUnit = lResUnits[iRand]

												NewUnit = pPlayer.initUnit(iUnit, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
												NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT1"), True)
												NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT2"), True)
												NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT3"), True)
												NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT4"), True)

												pCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"), -1)
												iReservists -= 1
												iMaintainUnits -= 1
												iCityUnits += 1

						# 2) Hire Mercenaries
						# Muessen Mercenaries angeheuert werden? AI Hire
						# 70% Archer
						# 30% Other
						# BETTER AI: half price
						PAE_Mercenaries.AI_doHireMercenaries(iPlayer, pCity, iMaintainUnits, iCityUnits, iEnemyUnits)


# PAE 7.24 zieht die Tickets nacheinander von den Versorgern in der Stadt ab, liefert die Anzahl der so versorgten Einheiten
def payUnitFoodByWagons(pCity, iPlayer, iFood):
		if iFood <= 0:
				return 0
		iLeft = iFood
		pCityPlot = pCity.plot()
		iWagon = gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")
		for i in range(pCityPlot.getNumUnits()):
				pLoopUnit = pCityPlot.getUnit(i)
				if pLoopUnit.getUnitType() == iWagon and pLoopUnit.getOwner() == iPlayer:
						iSupply = PAE_Unit.getSupply(pLoopUnit)
						iPay = min(iSupply, iLeft)
						if iPay > 0:
								PAE_Unit.setSupply(pLoopUnit, iSupply - iPay)
								iLeft -= iPay
						if iLeft <= 0:
								break
		return iFood / max(1, gc.getDefineINT("PAE_CITY_UNIT_FOOD"))


def doUnitSupply(pCity, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		pCityPlot = pCity.plot()
		popCity = pCity.getPopulation()

		iFactor = 1
		#iCityUnits = pCityPlot.getNumDefenders(iPlayer) # da sind SIEGE units dabei
		iCityUnits = 0
		iRange = pCityPlot.getNumUnits()
		for i in range(iRange):
				pLoopUnit = pCityPlot.getUnit(i)
				if pLoopUnit.isMilitaryHappiness() and pLoopUnit.getOwner() == iPlayer:
						iCityUnits += 1

		# bis Pop 3: 10 Einheiten erlaubt
		#if popCity < 3: iMaintainUnits = iCityUnits - 10
		# PAE 7.24 Versorger bezahlen die Nahrung der Truppen ueber dem Freibetrag, die DLL hat das beim Wachstum verrechnet.
		# Diese Einheiten zaehlen nicht zum Limit
		iWagonFood = pCity.getUnitFoodWagonUsed()
		iWagonUnits = payUnitFoodByWagons(pCity, iPlayer, iWagonFood)
		iMaintainUnits = iCityUnits - iWagonUnits - max(pCity.getYieldRate(0), 5)  # - pCity.getCorporationYield(0)

		if iMaintainUnits <= 0:
				return
		iMaintainUnitsAll = iMaintainUnits
		# PAE 7.23 Barbaren nur im ausfuehrlichen Log
		iLogLevel = 1
		if pPlayer.isBarbarian():
				iLogLevel = 2

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("YieldRate " + pCity.getName(),pCity.getYieldRate(0))), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iCityUnits",iCityUnits)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("iMaintainUnits",iMaintainUnits)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Handicap: 0 (Settler) - 8 (Deity) ; 5 = King
		# Handicap > -1: always
		if gc.getGame().getHandicapType() > -1 or pPlayer.isHuman():
				# choose units
				lUnitsAll = []
				iRange = pCityPlot.getNumUnits()
				for i in range(iRange):
						pLoopUnit = pCityPlot.getUnit(i)
						if pLoopUnit.getUnitCombatType() != -1 and pLoopUnit.getOwner() == iPlayer:
								# PAE 7.24 Versorger zahlen schon in payUnitFoodByWagons
								if pLoopUnit.getUnitCombatType() != gc.getInfoTypeForString("UNITCOMBAT_HEALER"):
										lUnitsAll.append(pLoopUnit)
				numUnits = len(lUnitsAll)

				if iMaintainUnits <= 0 or numUnits <= 0:
						return

				# harm units
				#lUnitIndex = CvUtil.shuffle(numUnits, gc.getGame().getSorenRand())[:iMaintainUnits]

				# Shuffle List
				#random.shuffle(lUnitsAll) => verursacht OOS (checked 01.12.2024)

				# while len(lUnitIndex)<iMaintainUnits and iI < 3*numUnits:
				# iI += 1
				# iRand = CvUtil.myRandom(numUnits, "nextUnitSupply")
				# if not iRand in lUnitIndex:
				# lUnitIndex.append(iRand)

				# Betrifft Stadt
				# 20%: -1 Pop wenn Pop > 3, 10% wenn Pop <= 3
				# 10%: FEATURE_SEUCHE
				iRand = CvUtil.myRandom(10, "seuche")
				# PAE 7.23 fuer das KI-Log
				iFoodBefore = pCity.getFood()
				szCityEffect = "keine, Nahrungslager %d" % iFoodBefore
				# - 1 Pop
				if iRand < 2 and popCity > 3 or iRand < 1:
						if pCity.getPopulation() > 1: pCity.changePopulation(-1)
						szCityEffect = "1 Einwohner weniger"
						# bCheckCityState = True
						if pPlayer.isHuman():
								CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNITS_STARVATION_2", (pCity.getName(), (pCity.getYieldRate(
										0) * iFactor - iCityUnits)*(-1))), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				# Seuche
				elif iRand == 2:
						pCityPlot.setFeatureType(gc.getInfoTypeForString("FEATURE_SEUCHE"), 1)
						szCityEffect = "Seuche"
						if pPlayer.isHuman():
								CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNITS_STARVATION_3", (pCity.getName(), (pCity.getYieldRate(
										0) * iFactor - iCityUnits)*(-1))), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				# less food
				elif pCity.getFood() > 10:
						# Warnung und -20% Food Storage
						# PAE 7.23 vorher getFood() / 100 * 20, das war bei weniger als 100 Nahrung immer 0
						iFoodStoreChange = pCity.getFood() * 20 / 100
						pCity.changeFood(-iFoodStoreChange)
						szCityEffect = "Nahrungslager %d minus %d" % (iFoodBefore, iFoodStoreChange)
						if pPlayer.isHuman():
								CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNITS_STARVATION_1", (pCity.getName(), (pCity.getYieldRate(
										0) * iFactor - iCityUnits)*(-1))), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				# ------

				# Betrifft Einheiten
				bCanJumpOutFromCity = canJumpOutFromCity(pCity)
				iJumpedOut = 0
				iHarm30 = 0
				iSetOut = 0
				iSet90 = 0
				iBonusOut = 0
				iMax = min(iMaintainUnits, len(lUnitsAll))
				lUnits = lUnitsAll
				for iI in range(iMax):
						iRand = CvUtil.myRandom(len(lUnits), "city unit supply: unit index harm")
						pUnit = lUnits[iRand]
						lUnits.remove(pUnit)
						# Unit nicht mehr killen (Weihnachtsbonus :D ab 7.12.2012)
						iDamage = pUnit.getDamage()
						if iDamage < 70:
								pUnit.changeDamage(30, False)
								iHarm30 += 1
								if gc.getPlayer(pUnit.getOwner()).isHuman():
										CyInterface().addMessage(pUnit.getOwner(), True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_NOSUPPLY_CITY",
										(pCity.getName(), pUnit.getName(), 30)), None, 2, None, ColorTypes(12), pUnit.getX(), pUnit.getY(), True, True)
						else:
								iJumpedOut += 1
								if pUnit.getDamage() < 85:
										pUnit.setDamage(85, pUnit.getOwner())
								if bCanJumpOutFromCity:
										pUnit.jumpToNearestValidPlot()
										iSetOut += 1
										if gc.getPlayer(pUnit.getOwner()).isHuman():
												CyInterface().addMessage(pUnit.getOwner(), True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNITS_STARVATION_4",
												(pCity.getName(), pUnit.getName())), None, 2, pUnit.getButton(), ColorTypes(12), pUnit.getX(), pUnit.getY(), True, True)
								else:
										pUnit.setDamage(90, pUnit.getOwner())
										iSet90 += 1

				# Wenn die Stadt durch Buildings stark heilt
				if iJumpedOut == 0 and bCanJumpOutFromCity:
						# Chance rauszuwerfen 33%
						if CvUtil.myRandom(3, "toomany1") == 1:
								iAnzahl = max(1, CvUtil.myRandom(iMaintainUnits, "toomany2"))
								#lUnitIndex2 = CvUtil.shuffle(iMaintainUnits, gc.getGame().getSorenRand())[:iAnzahl]
								lUnits = lUnitsAll
								iAnzahl = min(iAnzahl, len(lUnitsAll))
								for iI in range(iAnzahl):
										iRand = CvUtil.myRandom(len(lUnits), "city unit supply: unit index jump")
										pUnit = lUnits[iRand]
										lUnits.remove(pUnit)
										pUnit.jumpToNearestValidPlot()
										iBonusOut += 1
										if pPlayer.isHuman():
												CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_UNITS_STARVATION_4",
												(pCity.getName(), pUnit.getName())), "AS2D_STRIKE", 2, pUnit.getButton(), ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)

				# PAE 7.23 KI-Log: was die Versorgung angerichtet hat
				if not pPlayer.isHuman():
						szCiv = gc.getCivilizationInfo(pPlayer.getCivilizationType()).getType().replace("CIVILIZATION_", "")
						if bCanJumpOutFromCity:
								szOut = "frei"
						else:
								szOut = "versperrt, Feinde rundum"
						gc.getGame().logAIDecision(iLogLevel, "%s/P%d VERSORGUNG %s (Python): %d von %d Einheiten, Stadt: %s, Einheiten: %d mit 30 Schaden, %d schwer verletzt hinaus, %d bleiben auf 90 Schaden, %d zusaetzlich hinaus, Weg hinaus %s" % (
								szCiv, iPlayer, pCity.getName().encode("latin-1", "replace"), iCityUnits, iCityUnits - iMaintainUnitsAll, szCityEffect, iHarm30, iSetOut, iSet90, iBonusOut, szOut))



def canJumpOutFromCity(pCity):
		pPlayer = gc.getPlayer(pCity.getOwner())
		pTeam = gc.getTeam(pPlayer.getTeam())

		# Die Plots rund um die Stadt werden auf gegnerische Einheiten gecheckt
		iRange = 1
		iX = pCity.getX()
		iY = pCity.getY()
		for x in range(-iRange, iRange+1):
			for y in range(-iRange, iRange+1):
				loopPlot = plotXY(iX, iY, x, y)
				if loopPlot is not None and not loopPlot.isNone():
					if not loopPlot.isPeak() and not loopPlot.isWater() and not loopPlot.isImpassable():
						iNumUnits = loopPlot.getNumUnits()
						bEnemyUnits = False
						for i in range(iNumUnits):
							iOwner = loopPlot.getUnit(i).getOwner()
							if pTeam.isAtWar(gc.getPlayer(iOwner).getTeam()):
								if not loopPlot.getUnit(i).isInvisible(pPlayer.getTeam(), 0):
									bEnemyUnits = True
						if not bEnemyUnits:
							return True

		return False


def doJewRevolt(pCity):
		if pCity is None or pCity.isNone():
				return False

		iReligionType = gc.getInfoTypeForString("RELIGION_JUDAISM")
		iRangeMaxPlayers = gc.getMAX_PLAYERS()
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		if pPlayer.getStateReligion() == iReligionType:
				return False

		if pCity.happyLevel() < pCity.unhappyLevel(0):
				iChance = 3
		else:
				iChance = 1
		if iChance <= CvUtil.myRandom(50, "doJewRevolt"):
				return False

		#CivIsrael = CvUtil.findInfoTypeNum(gc.getCivilizationInfo, gc.getNumCivilizationInfos(), 'CIVILIZATION_ISRAEL')
		CivIsrael = gc.getInfoTypeForString("CIVILIZATION_ISRAEL")
		bIsraelAlive = False

		for i in range(iRangeMaxPlayers):
				loopPlayer = gc.getPlayer(i)
				# Israeliten sollen nur dann auftauchen, wenn es nicht bereits Israeliten gibt
				if loopPlayer.getCivilizationType() == CivIsrael and loopPlayer.isAlive():
						bIsraelAlive = True
						break

		# Israel versuchen zu erstellen
		iCivID = -1
		iCivID_new = -1
		iCivID_ex = -1
		if not bIsraelAlive:
				if gc.getGame().countCivPlayersAlive() < iRangeMaxPlayers:
						# nach einer bestehenden ISRAEL ID suchen
						for i in range(iRangeMaxPlayers):
								loopPlayer = gc.getPlayer(i)
								if loopPlayer.getCivilizationType() == CivIsrael and loopPlayer.isEverAlive():
										iCivID = i
										break
								if not loopPlayer.isEverAlive():
										iCivID_new = i
								if not loopPlayer.isAlive():
										iCivID_ex = i
						if iCivID == -1:
								if iCivID_new > -1:
										# freie PlayerID herausfinden
										iCivID = iCivID_new
								else:
										# wenn keine nagelneue ID frei ist, dann eine bestehende nehmen
										iCivID = iCivID_ex

		if iPlayer == gc.getGame().getActivePlayer():
				CyAudioGame().Play2DSound('AS2D_REVOLTSTART')

		# Einen guenstigen Plot auswaehlen
		rebelPlotArray = []
		rebelPlotArrayB = []
		iX = pCity.getX()
		iY = pCity.getY()

		for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
				loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
				if loopPlot and not loopPlot.isNone():
						if not loopPlot.isUnit() and loopPlot.getOwner() == iPlayer:
								if loopPlot.isHills():
										rebelPlotArray.append(loopPlot)
								elif not loopPlot.isWater() and not loopPlot.isImpassable() and not loopPlot.isCity():
										rebelPlotArrayB.append(loopPlot)
		if not rebelPlotArray:
				rebelPlotArray = rebelPlotArrayB

		if not rebelPlotArray:
				return False

		# es kann rebelliert werden
		if iCivID == -1:
				newPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
		else:
				# Israel erstellen
				if CvUtil.myRandom(2, "doJewRevolt2") == 0:
						CivLeader = gc.getInfoTypeForString("LEADER_SALOMO")
				else:
						CivLeader = gc.getInfoTypeForString("LEADER_DAVID")
				gc.getGame().addPlayer(iCivID, CivLeader, CivIsrael)
				newPlayer = gc.getPlayer(iCivID)
				newTeam = gc.getTeam(newPlayer.getTeam())

				# Techs geben
				xTeam = gc.getTeam(pPlayer.getTeam())
				iTechNum = gc.getNumTechInfos()
				for iTech in range(iTechNum):
						if gc.getTechInfo(iTech):
								if xTeam.isHasTech(iTech):
										if gc.getTechInfo(iTech).isTrade():
												newTeam.setHasTech(iTech, 1, iCivID, 0, 0)

				iTech = gc.getInfoTypeForString("TECH_MILIT_STRAT")
				if not newTeam.isHasTech(iTech):
						newTeam.setHasTech(iTech, 1, iCivID, 0, 0)

				# Krieg erklaeren
				pPlayer.AI_changeAttitudeExtra(iCivID, -4)
				pTeam = gc.getTeam(pPlayer.getTeam())
				pTeam.declareWar(newPlayer.getTeam(), 0, 6)

				newPlayer.setCurrentEra(3)
				newPlayer.setGold(500)

		# Rebells x 1.5 of city pop
		iNumRebels = int(pCity.getPopulation() * 1.5)

		# City Revolt
		# pCity.setOccupationTimer(iNumRebelx)
		# City Defender damage
		doCityRevolt(pCity, pCity.getPopulation() / 2)

		rebelTypeArray = [
				gc.getInfoTypeForString("UNIT_FREEDOM_FIGHTER"),
				gc.getInfoTypeForString("UNIT_ARCHER"),
				gc.getInfoTypeForString("UNIT_SPEARMAN"),
				gc.getInfoTypeForString("UNIT_MACCABEE")
		]

		for _ in range(iNumRebels):
				iPlot = CvUtil.myRandom(len(rebelPlotArray), "doJewRevolt3")
				iUnitType = CvUtil.myRandom(len(rebelTypeArray), "doJewRevolt4")
				newPlayer.initUnit(rebelTypeArray[iUnitType], rebelPlotArray[iPlot].getX(), rebelPlotArray[iPlot].getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)

		for iLoopPlayer in range(iRangeMaxPlayers):
				pLoopPlayer = gc.getPlayer(iLoopPlayer)
				if pLoopPlayer.isHuman():
						pLoopTeam = gc.getTeam(pLoopPlayer.getTeam())
						if pLoopTeam.isHasMet(pPlayer.getTeam()):
								if iLoopPlayer == iPlayer:
										iColor = 7
								else:
										iColor = 10
								CyInterface().addMessage(iLoopPlayer, True, 5, CyTranslator().getText("TXT_KEY_JEWISH_REVOLT", (pPlayer.getCivilizationAdjective(1), pCity.getName())), None,
												InterfaceMessageTypes.MESSAGE_TYPE_INFO, 'Art/Interface/Buttons/Units/button_freedom_fighter.dds', ColorTypes(iColor), pCity.getX(), pCity.getY(), True, True)
								if pLoopPlayer.getStateReligion() == iReligionType:
										if iCivID != -1:
												pLoopPlayer.AI_changeAttitudeExtra(iCivID, 2)

				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Juedische Freiheitskaempfer (Zeile 4284)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		return True

# Statthalter verlangt Tribut
def provinceTribute(pCity):
		if pCity is None or pCity.isNone():
				return False
		# getNumRealBuilding geht nicht
		# getNumBuilding geht auch nicht
		if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
				return False

		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		# PAE III
		#iCityIntervall = gc.getGame().getGameTurn() - pCity.getGameTurnFounded()
		# if iCityIntervall > 0 and iCityIntervall % 30 == 0 and iPlayer != -1:

		# PAE IV: 33 (3%), PAE V: 50 (2%)
		# if not gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_POLYARCHY")) and CvUtil.myRandom(50, "provinceTribute") < 1:

		if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_POLYARCHY")):
				return False
		bDoRebellion = False
		# PAE VI: alle 10 Runden, Chance 20%
		if pCity.getGameTurnFounded() % 10 == gc.getGame().getGameTurn() % 10 and CvUtil.myRandom(10, "provinceTribute") == 1:
				#bDoRebellion = False
				iBuildingClass = gc.getInfoTypeForString("BUILDINGCLASS_PROVINZPALAST")
				iGold = pPlayer.getGold()
				iTribut = pCity.getPopulation() * 6
				iTribut += CvUtil.myRandom(iTribut / 3, "Tribut")
				iTribut2 = iTribut / 2
				iBuildingHappiness = pCity.getBuildingHappyChange(iBuildingClass)
				# Human PopUp
				if pPlayer.isHuman():
						# Dies soll doppelte Popups in PB-Spielen vermeiden.
						if iPlayer == gc.getGame().getActivePlayer():
								iRand = gc.getASyncRand().get(11, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_")
								szText = CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_DEMAND_"+str(iRand)), (pCity.getName(), iTribut))
								szText += CyTranslator().getText("[NEWLINE][NEWLINE]", ()) + CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_STATTHALTER_HALTUNG"), ())
								szText += u": %d " % (abs(iBuildingHappiness))
								if iBuildingHappiness < 0:
										szText += CyTranslator().getText("[ICON_UNHAPPY]", ())
								else:
										szText += CyTranslator().getText("[ICON_HAPPY]", ())

								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(szText)
								popupInfo.setData1(iPlayer)
								popupInfo.setData2(pCity.getID())
								popupInfo.setData3(iTribut)
								popupInfo.setOnClickedPythonCallback("popupProvinzPayment")  # ModNetMessage 678

								if iGold >= iTribut:
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_1", (iTribut,)), "")
								if iGold >= iTribut2:
										popupInfo.addPythonButton(CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_2"), (iTribut2,)), "")
								if iGold > 0 and iGold < iTribut2:
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_2_1", (iGold,)), "")
								iRand = 1 + gc.getASyncRand().get(10, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_3_")
								popupInfo.addPythonButton(CyTranslator().getText(getGovernorTextKey(pCity, "TXT_KEY_POPUP_PROVINZHAUPTSTADT_ANSWER_3_"+str(iRand)), ()), "")

								popupInfo.addPopup(iPlayer)
				else:
						# AI
						# Wenn iGold > iTribut * 3: 1 - 20%, 2 - 80%, 3 - 0%
						# Wenn iGold > iTribut * 2: 1 - 10%, 2 - 80%, 3 - 10%
						# Wenn iGold >= iTribut:    1 -  0%, 2 - 80%, 3 - 20%
						# Wenn iGold >= iTribut2:   1 -  0%, 2 - 70%, 3 - 30%
						# Wenn iGold > 0:           1 -  0%, 2 - 60%, 3 - 40%
						iAddHappiness = -1
						iRand = CvUtil.myRandom(10, "provinceTribute2")
						iRandRebellion = CvUtil.myRandom(100, "provinceTribute3")
						bPaid = False
						bDouble = False

						if iGold > iTribut * 3:
								if iRand < 2:
										pPlayer.changeGold(-iTribut)
										iAddHappiness = 2
										bDouble = True
								else:
										pPlayer.changeGold(-iTribut2)
										iAddHappiness = 1
								bPaid = True

						elif iGold > iTribut * 2:
								if iRand == 0:
										pPlayer.changeGold(-iTribut)
										iAddHappiness = 2
										bDouble = True
								elif iRand < 9:
										pPlayer.changeGold(-iTribut2)
										iAddHappiness = 1
								bPaid = True

						elif iGold >= iTribut:
								if iRand < 8:
										pPlayer.changeGold(-iTribut2)
										iAddHappiness = 1
										bPaid = True

						elif iGold >= iTribut2:
								if iRand < 7:
										pPlayer.changeGold(-iTribut2)
										iAddHappiness = 1
										bPaid = True

						elif iGold >= 0:
								if iRand < 6:
										pPlayer.setGold(0)
										iAddHappiness = 0

						# Happiness setzen (Man muss immer den aktuellen Wert + die Aenderung setzen)
						pCity.setBuildingHappyChange(iBuildingClass, iBuildingHappiness + iAddHappiness)

						# Chance einer Rebellion: Unhappy Faces * Capital Distance
						iCityHappiness = pCity.happyLevel() - pCity.unhappyLevel(0)
						if iCityHappiness < 0:
								# Abstand zur Hauptstadt
								pCapital = pPlayer.getCapitalCity()
								if pCapital and not pCapital.isNone():
										iDistance = plotDistance(pCapital.getX(), pCapital.getY(), pCity.getX(), pCity.getY())
								else:
										iDistance = 20
								iChance = iCityHappiness * (-1) * iDistance
								if iChance > iRandRebellion:
										bDoRebellion = True

						if bDoRebellion:
								doProvinceRebellion(pCity)
						elif bPaid:
								eOrigCiv = gc.getCivilizationInfo(gc.getPlayer(pCity.getOriginalOwner()).getCivilizationType())
								# 1 Unit as gift:
								lGift = []

								iUnit = eOrigCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AUXILIAR"))
								if iUnit != -1:
										lGift.append(iUnit)
								else:
										lGift.append(gc.getInfoTypeForString("UNIT_AUXILIAR"))

								iUnit2 = gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE")
								if pCity.canTrain(iUnit2, 0, 0):
										lGift.append(iUnit2)
								# Food
								lGift.append(gc.getInfoTypeForString("UNIT_SUPPLY_FOOD"))
								# Slave
								if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")):
										lGift.append(gc.getInfoTypeForString("UNIT_SLAVE"))
								# Mounted
								if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STABLE")):
										lGift.append(gc.getInfoTypeForString("UNIT_HORSE"))
										lMounted = [
												gc.getInfoTypeForString("UNIT_CHARIOT"),
												gc.getInfoTypeForString("UNIT_HORSE_ARCHER"),
												gc.getInfoTypeForString("UNIT_HEAVY_HORSEMAN")
										]
										for iUnit in lMounted:
												if pCity.canTrain(iUnit, 0, 0):
														lGift.append(iUnit)
								# Elefant
								if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE")):
										lGift.append(gc.getInfoTypeForString("UNIT_ELEFANT"))
										if pCity.canTrain(gc.getInfoTypeForString("UNIT_WAR_ELEPHANT"), 0, 0):
												lGift.append(gc.getInfoTypeForString("UNIT_WAR_ELEPHANT"))

								iRand = CvUtil.myRandom(len(lGift), "provinceTribute4")
								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Provinz Tribut Unit",lGift[iRand])), None, 2, None, ColorTypes(10), 0, 0, False, False)

								CvUtil.spawnUnit(lGift[iRand], pCity.plot(), pPlayer)
								if bDouble:
										CvUtil.spawnUnit(lGift[iRand], pCity.plot(), pPlayer)
		return bDoRebellion

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Provinz-HS Tribut-PopUp (Zeile 4367)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)


def removeCivicBuilding(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)

		# Buildings with prereq bonus gets checked : remove chance 10%
		building = gc.getInfoTypeForString("BUILDING_BARRACKS")
		if pCity.isHasBuilding(building):
				# Civic: Berufssoldaten/Berufsarmee -> Ausbildungslager
				if not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_BERUFSARMEE")):
						if CvUtil.myRandom(10, "removeCivicBuilding") == 1:
								pCity.setNumRealBuilding(building, 0)
								# Meldung
								if pPlayer.isHuman():
										# Dies soll doppelte Popups in PB-Spielen vermeiden.
										if iPlayer == gc.getGame().getActivePlayer():
												szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_CIVIC_BARRACKS", (pCity.getName(), ))
												# Ingame Message
												CyInterface().addMessage(iPlayer, True, 10, szText, None, 2, gc.getBuildingInfo(building).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
												# PopUp
												popupInfo = CyPopupInfo()
												popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
												popupInfo.setText(szText)
												popupInfo.addPopup(iPlayer)
												# Log
												CvUtil.pyPrint(szText)
								return


def removeNoBonusNoBuilding(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)

		bLager = False
		lLager = [
				gc.getInfoTypeForString("BUILDING_LAGERHAUS"),
				gc.getInfoTypeForString("BUILDING_LAGERHAUS_ASSYRIA")
		]
		for building in lLager:
				if pCity.isHasBuilding(building):
						bLager = True
						break

		# Buildings with prereq bonus gets checked : remove chance 5%
		building = gc.getInfoTypeForString("BUILDING_SCHMIEDE_BRONZE")
		if pCity.isHasBuilding(building):
				if bLager:
						iRand = 20
				else:
						iRand = 10
				if CvUtil.myRandom(iRand, "removeNoBonusNoBuilding1") == 1:
						bonus0 = gc.getInfoTypeForString("BONUS_COPPER")
						# bonus1 = gc.getInfoTypeForString("BONUS_COAL")
						# bonus2 = gc.getInfoTypeForString("BONUS_ZINN")
						bonus = bonusMissing(pCity, building)
						if bonus != -1:
								pCity.setNumRealBuilding(building, 0)
								# Welche Resi
								if bonus == bonus0:
										szText = "TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_1"
								elif bonus == -2:
										szText = "TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_4"
								else:
										szText = "TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_2"
								# Meldung
								if pPlayer.isHuman():
										# Dies soll doppelte Popups in PB-Spielen vermeiden.
										if iPlayer == gc.getGame().getActivePlayer():
												if bonus == -2:
													szText = CyTranslator().getText(szText, (pCity.getName(), "", gc.getBuildingInfo(building).getDescription()))
												else:
													szText = CyTranslator().getText(szText, (pCity.getName(), gc.getBonusInfo(bonus).getDescription(), gc.getBuildingInfo(building).getDescription()))
												# Ingame Message
												CyInterface().addMessage(iPlayer, True, 10, szText, None, 2, gc.getBuildingInfo(building).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
												# Pop up
												popupInfo = CyPopupInfo()
												popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
												popupInfo.setText(szText)
												popupInfo.addPopup(iPlayer)
												# Log
												CvUtil.pyPrint(szText)
								return

		lBuildings = [
				gc.getInfoTypeForString("BUILDING_GRANARY"),
				gc.getInfoTypeForString("BUILDING_BRAUSTAETTE"),
				gc.getInfoTypeForString("BUILDING_BROTMANUFAKTUR")
		]
		if bLager:
				iRand = 30
		else:
				iRand = 15
		for building in lBuildings:
				if pCity.isHasBuilding(building):
						if CvUtil.myRandom(iRand, "removeNoBonusNoBuilding2") == 1:
								# bonus1 = gc.getInfoTypeForString("BONUS_WHEAT")
								# bonus2 = gc.getInfoTypeForString("BONUS_GERSTE")
								# bonus3 = gc.getInfoTypeForString("BONUS_HAFER")
								# bonus4 = gc.getInfoTypeForString("BONUS_ROGGEN")
								# bonus5 = gc.getInfoTypeForString("BONUS_HIRSE")
								bonus = bonusMissing(pCity, building)
								if bonus != -1:
										pCity.setNumRealBuilding(building, 0)
										# Meldung
										if pPlayer.isHuman():
												# Dies soll doppelte Popups in PB-Spielen vermeiden.
												if iPlayer == gc.getGame().getActivePlayer():
														if bonus == -2:
																szText = "TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_4"
														else:
																szText = "TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_3"
														szText = CyTranslator().getText(szText, (pCity.getName(), "", gc.getBuildingInfo(building).getDescription()))
														# Ingame message
														CyInterface().addMessage(iPlayer, True, 10, szText, None, 2, gc.getBuildingInfo(building).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
														# Pop Up
														popupInfo = CyPopupInfo()
														popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
														popupInfo.setText(szText)
														popupInfo.addPopup(iPlayer)
														# Log
														CvUtil.pyPrint(szText)
										return

		# Resourcen, die im Handelsnetz sein muessen
		lBuildings = [
				gc.getInfoTypeForString("BUILDING_GRANARY2"),
				gc.getInfoTypeForString("BUILDING_SCHMIEDE_MESSING"),
				gc.getInfoTypeForString("BUILDING_GOLDSCHMIED"),
				gc.getInfoTypeForString("BUILDING_JUWELIER"),
				gc.getInfoTypeForString("BUILDING_BILDHAUER"),
				gc.getInfoTypeForString("BUILDING_GUSS_IRON"),
				gc.getInfoTypeForString("BUILDING_FORGE_WEAPONS")
		]
		if bLager:
				iRand = 30
		else:
				iRand = 15
		for building in lBuildings:
				if pCity.isHasBuilding(building):
						if CvUtil.myRandom(iRand, "removeNoBonusNoBuilding3") == 1:
								bonus = bonusMissing(pCity, building)
								if bonus != -1:
										pCity.setNumRealBuilding(building, 0)
										# Meldung
										if pPlayer.isHuman():
												if iPlayer == gc.getGame().getActivePlayer():
														if bonus == -2:
																# In %s1 wurde aufgrund fehlender Güter das Gebäude %s3 abgebaut.
																szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_4", (pCity.getName(),"",gc.getBuildingInfo(building).getDescription()))
														else:
																# In %s1_city wurde durch das Fehlen der Bonusresource %s2_resource das Gebäude %s3_building abgebaut.
																szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_1", (pCity.getName(), gc.getBonusInfo(bonus).getDescription(), gc.getBuildingInfo(building).getDescription()))
														# Ingame message
														CyInterface().addMessage(iPlayer, True, 10, szText, None, 2, gc.getBuildingInfo(building).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
														# Pop up
														popupInfo = CyPopupInfo()
														popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
														popupInfo.setText(szText)
														popupInfo.addPopup(iPlayer)
														# Log
														CvUtil.pyPrint(szText)
										return

		# Resourcen, die im Stadtkreis sein muessen
		# Listen stehen auch in CvGameUtils (!)
		lBuildings = [
				gc.getInfoTypeForString("BUILDING_STABLE"),
				gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE"),
				gc.getInfoTypeForString("BUILDING_CAMEL_STABLE"),
				gc.getInfoTypeForString("BUILDING_WINERY"),
				gc.getInfoTypeForString("BUILDING_PAPYRUSPOST"),
				gc.getInfoTypeForString("BUILDING_MUREX"),
				#gc.getInfoTypeForString("BUILDING_GERBEREI")
		]
		lBuildings2 = [
				gc.getInfoTypeForString("BUILDING_GUSS_BLEI"),
				gc.getInfoTypeForString("BUILDING_GUSS_COPPER"),
				gc.getInfoTypeForString("BUILDING_GUSS_ZINN"),
				gc.getInfoTypeForString("BUILDING_GUSS_ZINK"),
				gc.getInfoTypeForString("BUILDING_WINDOFEN_NATIONAL")
		]
		# Buildings mit 3x3 Radius
		lBuildings3x3 = [
				gc.getInfoTypeForString("BUILDING_FURRIER"),
				gc.getInfoTypeForString("BUILDING_IVORY_MARKET"),
				gc.getInfoTypeForString("BUILDING_MARMOR_WERKSTATT")
		]
		if bLager:
				iRand = 20
		else:
				iRand = 5
		for building in lBuildings + lBuildings2 + lBuildings3x3:
				if pCity.isHasBuilding(building):
						if CvUtil.myRandom(iRand, "removeNoBonusNoBuilding4") == 1:
								if building in lBuildings3x3:
										bonus = bonusMissingCity3x3(pCity, building)
								else:
										bonus = bonusMissingCity(pCity, building)
								if bonus != -1:
										pCity.setNumRealBuilding(building, 0)
										# Meldung
										if pPlayer.isHuman():
												# Dies soll doppelte Popups in PB-Spielen vermeiden.
												if iPlayer == gc.getGame().getActivePlayer():
														if building in lBuildings2:
																# In %s1_city wurde durch das Fehlen der Rohstoffe von %s2_resource das Gebäude %s3_building abgebaut
																szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_5", (pCity.getName(), gc.getBonusInfo(bonus).getDescription(), gc.getBuildingInfo(building).getDescription()))
														elif bonus == -2:
																# In %s1 wurde auf Grund fehlender Güter das Gebäude %s3 abgebaut.
																szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_4", (pCity.getName(), "", gc.getBuildingInfo(building).getDescription()))
														else:
																# In %s1_city wurde durch das Fehlen der Bonusresource %s2_resource das Gebäude %s3_building abgebaut.
																szText = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_NOBONUSNOBUILDING_1", (pCity.getName(), gc.getBonusInfo(bonus).getDescription(), gc.getBuildingInfo(building).getDescription()))
														# Ingame message
														CyInterface().addMessage(iPlayer, True, 10, szText, None, 2, gc.getBuildingInfo(building).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
														# Pop up
														popupInfo = CyPopupInfo()
														popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
														popupInfo.setText(szText)
														popupInfo.addPopup(iPlayer)
														# Log
														CvUtil.pyPrint(szText)
										return


def bonusMissing(pCity, eBuilding):
		eBonus = gc.getBuildingInfo(eBuilding).getPrereqAndBonus()
		if eBonus != -1:
				if not pCity.hasBonus(eBonus):
						return eBonus

		lBonus2 = []
		for iI in range(gc.getNUM_BUILDING_PREREQ_OR_BONUSES()):
				eBonus2 = gc.getBuildingInfo(eBuilding).getPrereqOrBonuses(iI)
				if eBonus2 != -1:
						if pCity.hasBonus(eBonus2):
								return -1
						lBonus2.append(eBonus2)

		if lBonus2:
				if len(lBonus2) > 1: return -2
				else: return eBonus2

		return -1


def bonusMissingCity(pCity, eBuilding):
		# Erste Abhängigkeit: fixes Bonusgut
		bBonus1Missing = False
		eBonus = gc.getBuildingInfo(eBuilding).getPrereqAndBonus()
		if eBonus != -1:
			bBonus1Missing = True
			for iI in range(gc.getNUM_CITY_PLOTS()):
				loopPlot = pCity.getCityIndexPlot(iI)
				if loopPlot is not None and not loopPlot.isNone():
					if loopPlot.getBonusType(-1) == eBonus:
						iImp = loopPlot.getImprovementType()
						if iImp != -1 and (gc.getImprovementInfo(iImp).isImprovementBonusTrade(eBonus) or gc.getImprovementInfo(iImp).isActsAsCity()):
							bBonus1Missing = False
			if bBonus1Missing:
				return eBonus

		# Zweite Abhängigkeit: bonus1 AND (bonus2 OR bonus3 OR ...)
		lBonus2 = []
		for iI in range(gc.getNUM_BUILDING_PREREQ_OR_BONUSES()):
			eBonus2 = gc.getBuildingInfo(eBuilding).getPrereqOrBonuses(iI)
			if eBonus2 != -1:
				lBonus2.append(eBonus2)

		if lBonus2:
			# wenn Bonus1 notwendig ist, dann reicht es, wenn die OR-Boni im Handelsnetz sind
			eBonus2 = lBonus2[0]
			if eBonus != -1:
				for eBonus2 in lBonus2:
					if pCity.hasBonus(eBonus2):
						return -1
			else:
				for iI in range(gc.getNUM_CITY_PLOTS()):
					loopPlot = pCity.getCityIndexPlot(iI)
					if loopPlot is not None and not loopPlot.isNone():
						eBonusPlot = loopPlot.getBonusType(-1)
						if eBonusPlot in lBonus2:
							eBonus2 = eBonusPlot
							iImp = loopPlot.getImprovementType()
							if iImp != -1 and (gc.getImprovementInfo(iImp).isImprovementBonusTrade(eBonusPlot) or gc.getImprovementInfo(iImp).isActsAsCity()):
								return -1

			#if len(lBonus2) > 1: return -2
			#else:
			return eBonus2

		return -1


def bonusMissingCity3x3(pCity, eBuilding):
		iRange = 3
		iX = pCity.getX()
		iY = pCity.getY()
		# Erste Abhängigkeit: fixes Bonusgut
		bBonus1Missing = False
		eBonus = gc.getBuildingInfo(eBuilding).getPrereqAndBonus()
		if eBonus != -1:
			bBonus1Missing = True
			for i in range(-iRange, iRange+1):
				for j in range(-iRange, iRange+1):
					loopPlot = plotXY(iX, iY, i, j)
					if loopPlot is not None and not loopPlot.isNone():
						if loopPlot.getBonusType(loopPlot.getOwner()) == eBonus:
							#iImp = loopPlot.getImprovementType()
							#if iImp != -1 and (gc.getImprovementInfo(iImp).isImprovementBonusMakesValid(eBonus) or gc.getImprovementInfo(iImp).isActsAsCity()):
							bBonus1Missing = False
			if bBonus1Missing:
				return eBonus

		# Zweite Abhängigkeit: (bonus1 AND) (bonus2 OR bonus3 OR ...) OR (bonus2 or bonus3)
		lBonus2 = []
		for iI in range(gc.getNUM_BUILDING_PREREQ_OR_BONUSES()):
			eBonus2 = gc.getBuildingInfo(eBuilding).getPrereqOrBonuses(iI)
			if eBonus2 != -1:
				lBonus2.append(eBonus2)

		if lBonus2:
			# wenn Bonus1 notwendig ist, dann reicht es, wenn die OR-Boni im Handelsnetz sind
			eBonus2 = lBonus2[0]
			if eBonus != -1:
				for eBonus2 in lBonus2:
					if pCity.hasBonus(eBonus2):
						return -1
			else:
				for i in range(-iRange, iRange+1):
					for j in range(-iRange, iRange+1):
						loopPlot = plotXY(iX, iY, i, j)
						if loopPlot is not None and not loopPlot.isNone():
							eBonusOnPlot = loopPlot.getBonusType(loopPlot.getOwner())
							if eBonusOnPlot in lBonus2:
								#eBonus2 = eBonusOnPlot
								#iImp = loopPlot.getImprovementType()
								#if iImp != -1 and (gc.getImprovementInfo(iImp).isImprovementBonusMakesValid(eBonusOnPlot) or gc.getImprovementInfo(iImp).isActsAsCity()):
								return -1
			#if len(lBonus2) > 1: return -2
			#else:
			return eBonus2

		return -1


# PAE 7.24 Gebaeude mit Limit pro Ressource im Reich
# gibt maximale Anzahl und Liste aus Bonus, Anzahl zurueck
def getBonusBuildingLimit(pPlayer, eBuilding):
		if eBuilding == L.BUILDING_SCHMIEDE_BRONZE:
				lBonus = [L.BONUS_COPPER, L.BONUS_COAL, L.BONUS_ZINN]
		elif eBuilding == L.BUILDING_SCHMIEDE_MESSING:
				lBonus = [L.BONUS_COPPER, L.BONUS_ZINK]
		elif eBuilding == L.BUILDING_GOLDSCHMIED:
				lBonus = [L.BONUS_GOLD, L.BONUS_SILVER, L.BONUS_PEARL, L.BONUS_GEMS, L.BONUS_BERNSTEIN]
		elif eBuilding == L.BUILDING_GUSS_IRON:
				lBonus = [L.BONUS_IRON]
		else:
				return 0, []

		lAnz = [pPlayer.getNumAvailableBonuses(eBonus) for eBonus in lBonus]
		if eBuilding == L.BUILDING_SCHMIEDE_BRONZE:
				iMax = min(lAnz[0], lAnz[1] + lAnz[2])
		elif eBuilding == L.BUILDING_SCHMIEDE_MESSING:
				iMax = min(lAnz)
		else:
				iMax = max(lAnz)
		return iMax, zip(lBonus, lAnz)


# PAE 7.24 Inlandsberater Seite 8: Gebaeude mit Reichslimit und Gebaeude mit Ressource bei der Stadt
# nur Gebaeude, die die Zivilisation bauen kann
def getAdvisorBonusBuildings(pPlayer):
		lLimit = [L.BUILDING_SCHMIEDE_BRONZE, L.BUILDING_SCHMIEDE_MESSING, L.BUILDING_GUSS_IRON, L.BUILDING_GOLDSCHMIED]
		lLocal = [L.BUILDING_GUSS_COPPER, L.BUILDING_GUSS_ZINN, L.BUILDING_GUSS_BLEI, L.BUILDING_GUSS_ZINK,
				L.BUILDING_MARMOR_WERKSTATT, L.BUILDING_IVORY_MARKET, L.BUILDING_FURRIER, L.BUILDING_WINERY,
				L.BUILDING_PAPYRUSPOST, L.BUILDING_MUREX] + L.LStrategicBonusBuildings
		pCiv = gc.getCivilizationInfo(pPlayer.getCivilizationType())
		lResult = []
		for lList in [lLimit, lLocal]:
				lResult.append([e for e in lList if e != -1 and pCiv.getCivilizationBuildings(gc.getBuildingInfo(e).getBuildingClassType()) == e])
		return lResult


# PAE 7.24 Liegt eine passende Ressource bei der Stadt, egal ob erschlossen
# nur Felder und Ressourcen, die das Team schon kennt
def isBuildingBonusNearby(pCity, eBuilding):
		eTeam = pCity.getTeam()
		pInfo = gc.getBuildingInfo(eBuilding)
		if pInfo.getPrereqAndBonus() != -1:
				lBonus = [pInfo.getPrereqAndBonus()]
		else:
				lBonus = []
				for iI in range(gc.getNUM_BUILDING_PREREQ_OR_BONUSES()):
						if pInfo.getPrereqOrBonuses(iI) != -1:
								lBonus.append(pInfo.getPrereqOrBonuses(iI))

		if eBuilding in L.LBonusBuildings3x3:
				iRange = 3
				lPlots = [plotXY(pCity.getX(), pCity.getY(), i, j) for i in range(-iRange, iRange+1) for j in range(-iRange, iRange+1)]
		else:
				lPlots = [pCity.getCityIndexPlot(i) for i in range(gc.getNUM_CITY_PLOTS())]

		for loopPlot in lPlots:
				if loopPlot is not None and not loopPlot.isNone():
						if loopPlot.isRevealed(eTeam, False) and loopPlot.getBonusType(eTeam) in lBonus:
								return True
		return False


def onEmigrantBuilt(city, unit):
		#iPlayer = city.getOwner()
		#pPlayer = gc.getPlayer(iPlayer)
		pPlot = city.plot()
		iPop = city.getPopulation()
		# Einheit die richtige Kultur geben
		# iPlayerCulture = city.findHighestCulture() Klappt nicht, da Kultur des Stadtplots benoetigt wird
		# Muss selbst bestimmt werden, da plot.findHighestCultureTeam() das Team, aber nicht die Civ zurueckgibt
		iRange = gc.getMAX_PLAYERS()
		iPlayerCulture = -1
		iValueCulture = -1
		for i in range(iRange):
				if pPlot.getCulture(i) > iValueCulture:
						iValueCulture = pPlot.getCulture(i)
						iPlayerCulture = i
		# Sollte auf dem Plot keine Kultur sein (geht eigentlich nicht...), gehoert der Auswanderer zur Kultur des Besitzers
		if iValueCulture < 1:
				iPlayerCulture = unit.getOwner()
		CvUtil.addScriptData(unit, "p", iPlayerCulture)
		# Kultur von dem Stadtplot abziehen
		iCulture = pPlot.getCulture(iPlayerCulture) / iPop
		pPlot.changeCulture(iPlayerCulture, -iCulture, 1)
		# Pop senken, Nahrungslager leeren
		city.setFood(0)

		# Religion vergeben
		PAE_Unit.setUnitReligion(unit)

		if iPop > 1: # and pPlayer.isHuman():
				city.changePopulation(-1)

		doCheckCityState(city)
		# ***TEST***
		# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Auswanderer gebaut. Pop",iPop)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(city.getName(),city.getOwner())), None, 2, None, ColorTypes(10), 0, 0, False, False)


def doEmigrantSpawn(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		popCity = pCity.getPopulation()
		popNeu = max(1, popCity - 1)
		text = ""
		bRevoltDanger = False
		bRevoltDangerWarning = False
		iChance = 3
		iCityUnhappy = pCity.unhappyLevel(0) - pCity.happyLevel()
		iTaxesLimit = getTaxesLimit(pPlayer)

		# Unhappiness per non state religion (by Dertuek)
		iHappNonState = pPlayer.getNonStateReligionHappiness()
		if iHappNonState < 0:
				iStateReligion = pPlayer.getStateReligion()
				iCurrentTurn = gc.getGame().getElapsedGameTurns()
				for iRel in range(gc.getNumReligionInfos()):
						if pCity.isHasReligion(iRel):
								if gc.getGame().getReligionGameTurnFounded(iRel) == iCurrentTurn and \
												iRel != iStateReligion and \
												pPlayer.hasHolyCity(iRel):
										# The player just has founded the religion and had no time to convert to it
										#  => Don't count the malus just this turn
										iCityUnhappy += iHappNonState

		iCityUnhealthy = pCity.badHealth(False) - pCity.goodHealth()
		if iCityUnhappy > 0 or iCityUnhealthy > 0:
				bRevoltDanger = True
				if iCityUnhealthy > 0:
						text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS_2", (pCity.getName(), popNeu, popCity))
				else:
						text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS", (pCity.getName(), popNeu, popCity))
				if iCityUnhappy < 0:
						iCityUnhappy = 0
				if iCityUnhealthy <= 0:
						iCityUnhealthy = 0
				iChance = (iCityUnhappy + iCityUnhealthy) * 4  # * popCity
		elif pPlayer.getAnarchyTurns() > 0:
				bRevoltDanger = True
				text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS_3", (pCity.getName(), popNeu, popCity))
		elif pPlayer.getStateReligion() != -1 and not pCity.isHasReligion(pPlayer.getStateReligion()) and not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_HENOTHEISM")):  # PAE 7.24 Henotheismus ohne Auswanderung
				bRevoltDanger = True
				text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS_4", (pCity.getName(), popNeu, popCity))
				if CvUtil.myRandom(2, "doEmigrantSpawnWarning") == 1:
						bRevoltDangerWarning = True
						text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS_4_WARNING", (pCity.getName(),))
		elif pPlayer.getCommercePercent(0) > iTaxesLimit:
				iChance = int((pPlayer.getCommercePercent(0) - iTaxesLimit) / 10) # 7.23 je 10 Prozent ein Zufriedener, vorher 5
				# Pro Happy Citizen 5% Nachlass
				iChance = iChance - pCity.happyLevel() + pCity.unhappyLevel(0)
				bRevoltDanger = iChance > 0
				text = CyTranslator().getText("TXT_KEY_MESSAGE_CITY_EMIGRANTS_5", (pCity.getName(), popNeu, popCity))

		if bRevoltDanger:
				if CvUtil.myRandom(100, "doEmigrantSpawn") < iChance:

						if bRevoltDangerWarning:
							if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 20, text, "AS2D_REVOLTSTART", InterfaceMessageTypes.MESSAGE_TYPE_INFO,
								"Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(6), pCity.getX(), pCity.getY(), True, True)
							return

						iUnitType = gc.getInfoTypeForString("UNIT_EMIGRANT")
						NewUnit = pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)

						# Einheit die richtige Kultur geben
						iPlayerCulture = pCity.findHighestCulture()
						if iPlayerCulture == -1:
								iPlayerCulture = iPlayer
						CvUtil.addScriptData(NewUnit, "p", iPlayerCulture)
						# Kultur von der Stadt abziehen
						iCulture = pCity.getCulture(iPlayerCulture)
						pCity.changeCulture(iPlayerCulture, -(iCulture/5), 1)

						# Einheit eine Religion geben
						PAE_Unit.setUnitReligion(NewUnit)

						pCity.setPopulation(popNeu)
						doCheckCityState(pCity)

						if not pPlayer.isHuman():
								PAE_Sklaven.doAIReleaseSlaves(pCity)

						if pPlayer.isHuman() and text != "":
								CyInterface().addMessage(iPlayer, True, 20, text, "AS2D_REVOLTSTART", InterfaceMessageTypes.MESSAGE_TYPE_INFO,
								"Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Emigrant verlaesst Stadt (Zeile 3624)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)


def doLeprosy(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		bDecline = False
		if pCity.goodHealth() < pCity.badHealth(False):
				iChance = pCity.badHealth(False) - pCity.goodHealth()
				# PAE V: less chance for AI
				if not pPlayer.isHuman():
						iChance = iChance // 3

				if CvUtil.myRandom(100, "doLeprosy") < iChance:
						iOldPop = pCity.getPopulation()

						# Leprakolonie nimmt nur 1 POP
						iBuilding = gc.getInfoTypeForString('BUILDING_LEPRAKOLONIE')
						if pCity.isHasBuilding(iBuilding):
								iNewPop = max(1, iOldPop - 1)
								if pPlayer.isHuman():
										CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_LEBRA_1", (pCity.getName(), )), "AS2D_PLAGUE", 2, None, ColorTypes(13), pCity.getX(),  pCity.getY(), True, True)
						else:
								iRandPop = CvUtil.myRandom(int(round(pCity.getPopulation() / 2)), "doLeprosy2") + 1
								iNewPop = max(1, iOldPop - iRandPop)
								# City Revolt
								# pCity.setOccupationTimer(1)
								if pPlayer.isHuman():
										CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_LEBRA_2",
														(pCity.getName(), iNewPop, iOldPop)), "AS2D_PLAGUE", 2, None, ColorTypes(13), pCity.getX(),  pCity.getY(), True, True)

						pCity.setPopulation(iNewPop)
						bDecline = True

						if not pPlayer.isHuman():
								PAE_Sklaven.doAIReleaseSlaves(pCity)

						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Lepra (Zeile 3660)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		return bDecline


# Chance: 2% pro ungesunden Bürger
def doSpawnPest(pCity):
		if pCity is None or pCity.isNone():
				return False

		iChance = pCity.badHealth(False) - pCity.goodHealth()
		if iChance > 0:
				iChance *= 2
				iPlayer = pCity.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				# PAE V: less chance for AI
				if not pPlayer.isHuman():
						iChance /= 2

				if CvUtil.myRandom(100, "doSpawnPest") < iChance:
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("doSpawnPest",iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						doSpawnPestToCity(pCity)
						return True

		return False


def doSpawnPestToCity(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iThisTeam = pPlayer.getTeam()
		pTeam = gc.getTeam(iThisTeam)

		#iMedicine1 = gc.getInfoTypeForString("TECH_MEDICINE1")
		#iMedicine2 = gc.getInfoTypeForString("TECH_MEDICINE2")
		#iMedicine3 = gc.getInfoTypeForString("TECH_MEDICINE3")
		#iMedicine4 = gc.getInfoTypeForString("TECH_HEILKUNDE")

		# City Revolt
		#if team.isHasTech(iMedicine1) or  team.isHasTech(iMedicine2) or  team.isHasTech(iMedicine3) or  team.isHasTech(iMedicine4): pCity.setOccupationTimer(2)
		# else: pCity.setOccupationTimer(3)
		# pCity.setOccupationTimer(1)

		# message for all
		iRange = gc.getMAX_PLAYERS()
		for iPlayer2 in range(iRange):
				pSecondPlayer = gc.getPlayer(iPlayer2)
				if pSecondPlayer.isHuman():
						iSecTeam = pSecondPlayer.getTeam()
						if pTeam.isHasMet(iSecTeam):
								CyInterface().addMessage(iPlayer2, True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_GLOBAL", (pCity.getName(), 0)),
												"AS2D_PLAGUE", 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(13), pCity.getX(),  pCity.getY(), True, True)

		# PAE 7.24 Irrglaube zur Pest
		if pPlayer.isHuman():
				iText = 1 + CvUtil.myRandom(20, "Pest Irrglaube")
				CyInterface().addMessage(iPlayer, True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_IRRGLAUBE_" + str(iText), (pCity.getName(),)),
								None, 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
		# end message

		# Plague building gets added into city
		iBuildingPlague = gc.getInfoTypeForString("BUILDING_PLAGUE")
		pCity.setNumRealBuilding(iBuildingPlague, 1)
		# PAE 7.24 Christenstadt: Buergerkrieg
		PAE_Christen.doDisasterCivilWar(pCity, "Pest")


def doPlagueEffects(pCity):
		iBuildingPlague = gc.getInfoTypeForString('BUILDING_PLAGUE')
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		#iCulture = pCity.getBuildingCommerceByBuilding(2, iBuildingPlague)
		iCulture = pCity.getCulture(iPlayer)
		iX = pCity.getX()
		iY = pCity.getY()
		# Calculation var
		iHappiness = pCity.getBuildingHappiness(iBuildingPlague)

		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Culture",iCulture)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Happiness",iHappiness)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Plots rundherum mit SeuchenFeature belasten
		if iHappiness == -5:
			feat_seuche = gc.getInfoTypeForString('FEATURE_SEUCHE')
			#for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
			#		loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
			for iI in range(gc.getNUM_CITY_PLOTS()):
				loopPlot = pCity.getCityIndexPlot(iI)
				if loopPlot is not None and not loopPlot.isNone():
					if not loopPlot.isWater() and not loopPlot.isPeak() and loopPlot.getFeatureType() == -1:
						loopPlot.setFeatureType(feat_seuche, 0)

		# Downgrade Improvements
		#if iHappiness == -4 or iHappiness == -2:
		if iHappiness > -5:
			improv1 = gc.getInfoTypeForString('IMPROVEMENT_COTTAGE')
			improv2 = gc.getInfoTypeForString('IMPROVEMENT_HAMLET')
			improv3 = gc.getInfoTypeForString('IMPROVEMENT_VILLAGE')
			improv4 = gc.getInfoTypeForString('IMPROVEMENT_TOWN')
			improv5 = gc.getInfoTypeForString('IMPROVEMENT_FARM')
			for iI in range(gc.getNUM_CITY_PLOTS()):
				loopPlot = pCity.getCityIndexPlot(iI)
				if loopPlot is not None and not loopPlot.isNone():
					iImprovement = loopPlot.getImprovementType()
					# 50% chance of downgrading
					iRand = CvUtil.myRandom(3, "doPlagueEffects")
					if iRand == 1:
						if iImprovement == improv2:   loopPlot.setImprovementType(improv1)
						elif iImprovement == improv3: loopPlot.setImprovementType(improv2)
						elif iImprovement == improv4: loopPlot.setImprovementType(improv3)
						elif iImprovement == improv5: loopPlot.setImprovementType(-1)

						# PAE 7.11: Vieh
						# PAE 7.13: extra chance
						iBonus = loopPlot.getBonusType(pPlayer.getTeam())
						if iBonus != -1 and iBonus in L.LMovingBonus and iBonus != gc.getInfoTypeForString("BONUS_FISH"):
							if CvUtil.myRandom(10, "doPlagueEffects4Cattle") == 1:
								loopPlot.setBonusType(-1)
								loopPlot.setImprovementType(-1)
								if pPlayer.isHuman():
									CyInterface().addMessage(iPlayer, True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_VIEH", (pCity.getName(), gc.getBonusInfo(iBonus).getDescription())),
									None, 2, gc.getBonusInfo(iBonus).getButton(), ColorTypes(13), loopPlot.getX(), loopPlot.getY(), True, True)


		# decline City pop
		# iThisTeam = pPlayer.getTeam()
		# team = gc.getTeam(iThisTeam)

		#iMedicine1 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE1')
		#iMedicine2 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE2')
		#iMedicine3 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_MEDICINE3')
		#iMedicine4 = CvUtil.findInfoTypeNum(gc.getTechInfo,gc.getNumTechInfos(),'TECH_HEILKUNDE')

		# Change City Pop
		iOldPop = pCity.getPopulation()
		# there is no medicine against plague :)
		# if team.isHasTech(iMedicine1) or  team.isHasTech(iMedicine2) or  team.isHasTech(iMedicine3) or  team.isHasTech(iMedicine4):
		# bis zu -2 pro turn
		iPopChange = 1 + CvUtil.myRandom(2, "doPlagueEffects2")

		# Slaves and Glads
		eSpecialistGlad = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
		eSpecialistHouse = gc.getInfoTypeForString("SPECIALIST_SLAVE")
		eSpecialistFood = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
		eSpecialistProd = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")

		iCityGlads = pCity.getFreeSpecialistCount(eSpecialistGlad)
		iCitySlavesHaus = pCity.getFreeSpecialistCount(eSpecialistHouse)
		iCitySlavesFood = pCity.getFreeSpecialistCount(eSpecialistFood)
		iCitySlavesProd = pCity.getFreeSpecialistCount(eSpecialistProd)

		# Pop
		iNewPop = max(1, iOldPop - iPopChange)

		# Message new Pop
		if pPlayer.isHuman():
				CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST", (pCity.getName(), iNewPop, iOldPop)), None, 2, None, ColorTypes(13), 0, 0, False, False)

		pCity.setPopulation(iNewPop)
		# end decline city pop

		# Sklaven sterben
		# Prio: Haus (min 1 bleibt), Food, Glads, Prod
		iSlaves = iCityGlads + iCitySlavesHaus + iCitySlavesFood + iCitySlavesProd
		while iSlaves > 0 and iPopChange > 0:
				if iCitySlavesHaus > 1:
						pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
						iCitySlavesHaus -= 1
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_HAUS", (pCity.getName(),)), None, 2, None, ColorTypes(7), 0, 0, False, False)
				elif iCitySlavesFood > 0:
						pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
						iCitySlavesFood -= 1
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_FOOD", (pCity.getName(),)), None, 2, None, ColorTypes(7), 0, 0, False, False)
				elif iCityGlads > 0:
						pCity.changeFreeSpecialistCount(eSpecialistGlad, -1)
						iCityGlads -= 1
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_GLAD", (pCity.getName(),)), None, 2, None, ColorTypes(7), 0, 0, False, False)
				elif iCitySlavesProd > 0:
						pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
						iCitySlavesProd -= 1
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_PROD", (pCity.getName(),)), None, 2, None, ColorTypes(7), 0, 0, False, False)
				iSlaves -= 1
				iPopChange -= 1

		# Hurt and kill units
		lMessageOwners = []
		for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
				loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
				if loopPlot is not None and not loopPlot.isNone():
						iRange = loopPlot.getNumUnits()
						for iUnit in range(iRange):
								iRand = CvUtil.myRandom(30, "doPlagueEffects3") + 15
								pLoopUnit = loopPlot.getUnit(iUnit)
								if pLoopUnit is not None:
										if pLoopUnit.getDamage() + iRand < 100:
												pLoopUnit.changeDamage(iRand, False)
										sOwner = pLoopUnit.getOwner()
										psOwner = gc.getPlayer(sOwner)
										if pLoopUnit.getDamage() > 95:
												if psOwner is not None and psOwner.isHuman():
														CyInterface().addMessage(sOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_KILL_UNIT", (pLoopUnit.getName(), pCity.getName())),
																		None, 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(12), loopPlot.getX(), loopPlot.getY(), True, True)
												# pLoopUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
												pLoopUnit.kill(True, -1)  # RAMK_CTD
										if psOwner is not None and psOwner.isHuman():
												if sOwner not in lMessageOwners:
														lMessageOwners.append(sOwner)
														CyInterface().addMessage(sOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_2", (pCity.getName(), 0)),
																		None, 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(12), iX, iY, True, True)

		# Change City Culture
		iCultureNew = max(0, iCulture - 50)
		pCity.setCulture(iPlayer, iCultureNew, 1)

		# Calculation
		if iHappiness >= -1:
				# Building erneut initialisieren. CIV BUG.
				pCity.setBuildingHappyChange(gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), 0)
				# Building entfernen
				pCity.setNumRealBuilding(iBuildingPlague, 0)
				# Message
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST_DONE", (pCity.getName(), iNewPop, iOldPop)),
										"AS2D_WELOVEKING", 2, 'Art/Interface/Buttons/Actions/button_skull.dds', ColorTypes(8), pCity.getX(),  pCity.getY(), True, True)

		else:
				CvUtil.changeBuildingHappyChange(pCity, iBuildingPlague, +1)
				# # zum Gebaeude +1 Happiness addieren (-5,-4,..) - funkt leider nicht mit nur einer Zeile?!- Civ BUG?
				# if iHappiness == -5: pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), +1)
				# if iHappiness == -4: pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), +2)
				# if iHappiness == -3: pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), +3)
				# if iHappiness == -2: pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), +4)
				# if iHappiness == -1: pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), +5)
				# if iHappiness < -5:
				# pCity.setBuildingHappyChange (gc.getBuildingInfo(iBuildingPlague).getBuildingClassType(), 0)
				# pCity.setNumRealBuilding(iBuildingPlague,0)
				# pCity.setNumRealBuilding(iBuildingPlague,1)

		# spread plague 10%
		if CvUtil.myRandom(10, "spread Plague") == 1:
				doSpreadPlague(pCity)


def doStadtseuche(pCity):
		iBuilding = gc.getInfoTypeForString('BUILDING_SEUCHE')
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)

		# Change City Culture
		iCulture = pCity.getCulture(iPlayer)
		iCultureNew = max(0, iCulture - 50)
		pCity.setCulture(iPlayer, iCultureNew, 1)

		# Change City Pop
		iOldPop = pCity.getPopulation()
		iNewPop = max(1, iOldPop - 1)
		if pPlayer.isHuman():
				CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_PEST", (pCity.getName(), iNewPop, iOldPop)), None, 2, None, ColorTypes(13), 0, 0, False, False)
		pCity.setPopulation(iNewPop)

		# Calculation
		iCheck = pCity.getBuildingHealth(iBuilding)
		if iCheck >= -1:
				# Building erneut initialisieren. Dann entfernen. CIV BUG.
				pCity.setBuildingHealthChange(gc.getBuildingInfo(iBuilding).getBuildingClassType(), 0)
				pCity.setNumRealBuilding(iBuilding, 0)
		else:
				CvUtil.changeBuildingHealthChange(pCity, iBuilding, +1)

# diese Checks sind auch in CvRandomEventInterface.py (canTriggerCityFire) definiert !!
# und in CvMainInterface bei Brandgefahr/Stadtbrand
# 7.21: Brandschutz in Zehnteln, gemeinsam fuer Ereignis, Stadtbrand und Anzeige
def getCityFireProtection(pCity):
		iCityPop = pCity.getPopulation()
		iChance = 0
		# Feuerwehr: 90% Schutz
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_FEUERWEHR")):
			iChance = 9
		# Aquaedukt: 80% Schutz
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_AQUEDUCT")):
			iChance = 8
		# Bewässerung: 50% Schutz
		#elif (
		#	pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_LEVEE")) or
		#	pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_QANAT")) or
		#	pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_LEVEE2"))
		#	):
		#	iChance = 5
		# Zisterne: 7.23 mindestens 50 Prozent, kleine Staedte mehr
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ZISTERNE")):
			iChance = max(5, 12 - iCityPop)
		# Brunnen: 7.23 fest 50 Prozent
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_BRUNNEN")):
			iChance = 5
		return iChance


# 7.21: Brandgefahr in Prozent fuer die Anzeige, wie canTriggerCityFire
# Ereignis erst ab Pop 3 (iMinPopulation) und nicht am Aequator
def getCityFireChance(pCity):
		if pCity is None or pCity.isNone():
				return 0
		if pCity.getPopulation() < 3 or pCity.plot().getLatitude() <= 0:
				return 0
		return max(0, min(100, (10 - getCityFireProtection(pCity)) * 10))


# 7.21: Stufe der Brandgefahr: 0 keine, 1 gering, 2 mittel, 3 hoch, 4 sehr hoch
def getCityFireLevel(pCity):
		iChance = getCityFireChance(pCity)
		if iChance <= 0:
				return 0
		if iChance < 30:
				return 1
		if iChance <= 60:
				return 2
		if iChance <= 90:
				return 3
		return 4


def getCityFireLevelText(pCity):
		return CyTranslator().getText("TXT_KEY_PAE_FIRE_LEVEL_" + str(getCityFireLevel(pCity)), ())


# 7.21: Schutz der einzelnen Gebaeude in Prozent, gleiche Werte wie getCityFireProtection
# Reihenfolge = Rangfolge, es zaehlt nur das erste vorhandene
def getCityFireBuildings(pCity):
		iCityPop = pCity.getPopulation()
		return [
				(gc.getInfoTypeForString("BUILDING_FEUERWEHR"), 90, False),
				(gc.getInfoTypeForString("BUILDING_AQUEDUCT"), 80, False),
				(gc.getInfoTypeForString("BUILDING_ZISTERNE"), max(50, min(100, (12 - iCityPop) * 10)), True),
				(gc.getInfoTypeForString("BUILDING_BRUNNEN"), 50, False)
		]


# 7.21: Tooltip der Brandgefahr in der Stadtnamensleiste (Widget 749/21)
def getCityFireHelp(pCity):
		szText = CyTranslator().getText("TXT_KEY_MAIN_CITY_FIRE_DANGER", (getCityFireLevelText(pCity),))
		if pCity.getPopulation() < 3:
				szText += "\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_SMALL", ())
				return szText
		lBuildings = getCityFireBuildings(pCity)
		lBuilt = []
		lMissing = []
		iBest = 0
		for iBuilding, iProtect, bPop in lBuildings:
				if iBuilding == -1:
						continue
				if pCity.isHasBuilding(iBuilding):
						if not lBuilt:
								iBest = iProtect
						lBuilt.append((iBuilding, iProtect, bPop))
				else:
						lMissing.append((iBuilding, iProtect, bPop))

		szText += "\n\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_BUILT", ())
		if not lBuilt:
				szText += "\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_NONE", ())
		for iBuilding, iProtect, bPop in lBuilt:
				szText += "\n" + _getCityFireHelpLine(iBuilding, iProtect, bPop)
		if len(lBuilt) > 1:
				szText += "\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_BEST", ())

		# nur Gebaeude, die mehr schuetzen wuerden als der jetzige Schutz
		lBetter = [x for x in lMissing if x[1] > iBest]
		if lBetter:
				szText += "\n\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_MISSING", ())
				for iBuilding, iProtect, bPop in lBetter:
						szText += "\n" + _getCityFireHelpLine(iBuilding, iProtect, bPop)

		szText += "\n\n" + CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_NOTE", ())
		return szText


def _getCityFireHelpLine(iBuilding, iProtect, bPop):
		szName = gc.getBuildingInfo(iBuilding).getDescription()
		if bPop:
				return CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_BUILDING_POP", (szName, iProtect))
		return CyTranslator().getText("TXT_KEY_PAE_FIRE_HELP_BUILDING", (szName, iProtect))


# 7.21: Revolte-Status einer Stadt, gemeinsam fuer Stadtbildschirm und F1-Gefahrenseite
# Rueckgabe (Text, Stufe): Stufe 0 keine Gefahr, 1 Warnung (gelb), 2 Gefahr (rot)
# bFire: Brandgefahr ab Stufe hoch einbeziehen (Stadtbildschirm), die F1-Seite hat eine eigene Spalte
def getRevoltStatus(pCity, bFire=True):
		localText = CyTranslator()
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iCitySlaves = pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE")) + pCity.getFreeSpecialistCount(
				gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")) + pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD"))
		iCityGlads = pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GLADIATOR"))
		iCityPop = pCity.getPopulation()
		pTeam = gc.getTeam(pPlayer.getTeam())

		bRevoltWarning = False
		szBuffer = ""
		iCivilWarChance = getCityCivilWarChance(pCity)[1]

		if pCity.isDisorder():
				szBuffer = localText.getText("TXT_KEY_ANGER_RESISTANCE", ()).upper()
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
				szBuffer = localText.getText("TXT_KEY_CONCEPT_CIVIL_WAR", ()).upper()
		# PAE 7.23 Buergerkriegsgefahr bei Loyalitaet, seit 7.24 unter 25
		elif iCivilWarChance > 0:
				szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_LOYALTY", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), iCivilWarChance))
		elif pCity.goodHealth() < pCity.badHealth(0) and iCityPop > 4:
				if iCityPop > 8:
						szBuffer = localText.getText("TXT_KEY_MAIN_UNHEALTHY_PEST", (CyGame().getSymbolID(FontSymbols.UNHEALTHY_CHAR), ()))
				else:
						szBuffer = localText.getText("TXT_KEY_MAIN_UNHEALTHY_LEPRA", (CyGame().getSymbolID(FontSymbols.UNHEALTHY_CHAR), ()))
		elif iCityGlads + iCitySlaves > iCityPop:
				if iCityGlads > iCitySlaves:
						szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_GLADS", (CyGame().getSymbolID(FontSymbols.STRENGTH_CHAR), ()))
				else:
						szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_SLAVES", (CyGame().getSymbolID(FontSymbols.STRENGTH_CHAR), ()))

		# Freudenhaus (PAE 7.0)
		elif iCityPop > 5 and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_BORDELL")) and pTeam.isHasTech(gc.getInfoTypeForString("TECH_SYNKRETISMUS")):
				szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_BORDELL", (CyGame().getSymbolID(FontSymbols.UNHAPPY_CHAR), ()))

		# Fremde Kultur
		elif pCity.findHighestCulture() != iPlayer and pCity.findHighestCulture() != gc.getBARBARIAN_PLAYER():
				if pCity.getCulturePercentAnger() / 60 > 0:
						szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_NATIONALITY", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), (pCity.getCulturePercentAnger() / 60)))

		else:
				iTaxesLimit = getTaxesLimit(pPlayer)
				if szBuffer == "":
						iRel = pPlayer.getStateReligion()
						# Is grad Anarchie?
						if pPlayer.getAnarchyTurns() > 0:
								szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_ANARCHY", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))
						# Keine Reli oder Staatsreligion
						elif iRel != -1 and not pCity.isHasReligion(iRel) and not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_HENOTHEISM")) and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STADT")):
								szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_RELIGION", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))
						# Unhappiness
						elif pCity.unhappyLevel(0) > pCity.happyLevel():
								szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_UNHAPPY", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))

				# Zu viele Religionen
				if szBuffer == "":
						iAnz1, iAnz2 = getCityReligionCount(pCity)
						if iAnz1 > iAnz2:
								szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_RELIGION_LIMIT", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))

				# Hohe Steuern
				if szBuffer == "" and pPlayer.getCommercePercent(0) > iTaxesLimit:
						iChance = int((pPlayer.getCommercePercent(0) - iTaxesLimit) / 10) # 7.23 je 10 Prozent ein Zufriedener, vorher 5
						# Pro Happy Citizen 5% Nachlass
						iChance = iChance - pCity.happyLevel() + pCity.unhappyLevel(0)
						if iChance > 0:
								szBuffer = localText.getText("TXT_KEY_MAIN_REVOLT_TAXES", (gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar(), (iChance)))

				if szBuffer != "" and iCityPop < 4:
						bRevoltWarning = True

		if szBuffer != "":
				if bRevoltWarning:
						return (szBuffer, 1)
				return (szBuffer, 2)

		# Brandgefahr/Stadtbrand (PAE 7.8), 7.21: ab Stufe hoch mit dem naechsten fehlenden Gebaeude
		if bFire and getCityFireLevel(pCity) >= 3:
				if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_BRUNNEN")) and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ZISTERNE")):
						szBuffer = localText.getText("TXT_KEY_MAIN_BRANDGEFAHR_1", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))
				elif not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ZISTERNE")):
						szBuffer = localText.getText("TXT_KEY_MAIN_BRANDGEFAHR_2", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))
				else:
						szBuffer = localText.getText("TXT_KEY_MAIN_BRANDGEFAHR_3", (CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), ()))
				return (szBuffer, 1)

		return (localText.getText("TXT_KEY_MAIN_NO_DANGER", (CyGame().getSymbolID(FontSymbols.HAPPY_CHAR), ())), 0)


# 7.21: Religionen einer Stadt (vorhanden, erlaubt), Grenze wie bei der Revolte
def getCityReligionCount(pCity):
		if pCity.getPopulation() > 11:
				iMax = 3
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STADT")):
				iMax = 2
		else:
				iMax = 1
		iAnz = 0
		for j in range(gc.getNumReligionInfos()):
				if pCity.isHasReligion(j):
						iAnz += 1
		return (iAnz, iMax)


# 7.21: Auswanderung (Text, Chance in Prozent), Reihenfolge und Chancen wie in doEmigrantSpawn
def getEmigrationStatus(pCity):
		localText = CyTranslator()
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		pTeam = gc.getTeam(pPlayer.getTeam())
		iChance = 0
		if iPlayer == gc.getBARBARIAN_PLAYER():
				szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_AB_1", ("",))
		elif not pTeam.isHasTech(gc.getInfoTypeForString("TECH_COLONIZATION")):
				szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_AB_2", ("",))
		elif pCity.getPopulation() < 4:
				szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_AB_3", ("",))
		else:
				iCityUnhappy = pCity.unhappyLevel(0) - pCity.happyLevel()
				iCityUnhealthy = pCity.badHealth(False) - pCity.goodHealth()
				if iCityUnhappy > 0 or iCityUnhealthy > 0:
						if iCityUnhappy < 0:
								iCityUnhappy = 0
						if iCityUnhealthy < 0:
								iCityUnhealthy = 0
						iChance = (iCityUnhappy + iCityUnhealthy) * 4
						if iCityUnhappy > 0 and iCityUnhealthy > 0:
								szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_1", ("", iChance))
						elif iCityUnhappy > 0:
								szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_2", ("", iChance))
						else:
								szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_3", ("", iChance))
				elif pPlayer.getAnarchyTurns() > 0:
						iChance = 3
						szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_4", ("", 3))
				elif pPlayer.getStateReligion() != -1 and not pCity.isHasReligion(pPlayer.getStateReligion()) and not pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_HENOTHEISM")):  # PAE 7.24 Henotheismus ohne Auswanderung
						iChance = 3
						szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_5", ("", 3))
				else:
						iTaxesLimit = getTaxesLimit(pPlayer)
						iTax = int((pPlayer.getCommercePercent(0) - iTaxesLimit) / 10) - pCity.happyLevel() + pCity.unhappyLevel(0)
						if pPlayer.getCommercePercent(0) > iTaxesLimit and iTax > 0:
								iChance = iTax
								szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_DANGER_6", ("", iChance))
						else:
								szBuffer = localText.getText("TXT_KEY_MAIN_EMIGRATE_NO_DANGER", ("",))
		return (szBuffer, iChance)


# 7.21: Versorgung (versorgbare Einheiten, Einheiten in der Stadt)
def getSupplyStatus(pCity):
		# PAE 7.24 gezaehlt wie in doUnitSupply, von Versorgern bezahlte Einheiten erhoehen das Limit
		pPlot = pCity.plot()
		iOwner = pCity.getOwner()
		iUnits = 0
		for i in range(pPlot.getNumUnits()):
				pLoopUnit = pPlot.getUnit(i)
				if pLoopUnit.isMilitaryHappiness() and pLoopUnit.getOwner() == iOwner:
						iUnits += 1
		iWagonUnits = pCity.getUnitFoodWagon() / max(1, gc.getDefineINT("PAE_CITY_UNIT_FOOD"))
		return (max(pCity.getYieldRate(0), 5) + iWagonUnits, iUnits)


# 7.21: Grenzstadt = im Umkreis von 3 Feldern liegt Gebiet eines anderen Teams (auch Barbaren)
def isBorderCity(pCity):
		iTeam = pCity.getTeam()
		iX = pCity.getX()
		iY = pCity.getY()
		for i in range(-3, 4):
				for j in range(-3, 4):
						loopPlot = plotXY(iX, iY, i, j)
						if loopPlot is None or loopPlot.isNone():
								continue
						if loopPlot.isOwned() and loopPlot.getTeam() != iTeam:
								return True
		return False


# 7.21: Grenzstaedte eines Spielers, je Runde zwischengespeichert (cannotTrain wird sehr oft aufgerufen)
_dBorderCities = {}
def getBorderCities(iPlayer):
		tKey = (iPlayer, gc.getGame().getGameTurn())
		if _dBorderCities.get("key") != tKey:
				_dBorderCities.clear()
				_dBorderCities["key"] = tKey
				_dBorderCities["cities"] = [loopCity.getID() for loopCity in CvUtil.getCities(gc.getPlayer(iPlayer)) if isBorderCity(loopCity)]
		return _dBorderCities["cities"]


# Diese Funktion wird aktiviert, sobald es schon einen Stadtbrand gibt und die Auswirkungen dessen
def doStadtbrand(pCity):
		iBuilding = gc.getInfoTypeForString("BUILDING_FIRE")
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)

		# Brand verhindern
		iChance = getCityFireProtection(pCity)

		# Brandchance per turn
		if iChance < gc.getGame().getSorenRandNum(10, "City Fire in PAE_City") + 1:
			LBuildings = []
			iRange = gc.getNumBuildingInfos()
			for i in range(iRange):
					# PAE: nur echt gebaute Gebaeude (nicht frei durch Wunder/Konzern/Staatsform)
					if pCity.getNumRealBuilding(i) > 0:
							pBuildingInfo = gc.getBuildingInfo(i)
							# Wunder sollen (noch?) nicht betroffen sein
							iBuildingClass = pBuildingInfo.getBuildingClassType()
							if (not isWorldWonderClass(iBuildingClass) and 
								 not isTeamWonderClass(iBuildingClass) and 
								 not isNationalWonderClass(iBuildingClass) and
								 pBuildingInfo.getProductionCost() > 0
								): LBuildings.append(i)

			if len(LBuildings) > 0:
				iRand = CvUtil.myRandom(len(LBuildings), "Stadtbrand")
				xBuilding = LBuildings[iRand]
				pCity.setNumRealBuilding(xBuilding, 0)
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_FIRE_BUILDING", (pCity.getName(), gc.getBuildingInfo(xBuilding).getDescription())), None, 2, None, ColorTypes(13), 0, 0, False, False)

		# Calculation
		iCheck = pCity.getBuildingHappiness(iBuilding)
		if iCheck >= -1:
				# Building erneut initialisieren. Dann entfernen. CIV BUG.
				pCity.setBuildingHappyChange(gc.getBuildingInfo(iBuilding).getBuildingClassType(), 0)
				pCity.setNumRealBuilding(iBuilding, 0)
		else:
				CvUtil.changeBuildingHappyChange(pCity, iBuilding, +1)


# 7.23: Stadtruinen werden als Baumaterial verbaut und verschwinden mit Chance 1 zu 20 je Runde
def doCityRuinsDecay(pCity):
		iBuilding = gc.getInfoTypeForString("BUILDING_CITY_RUINS")
		if pCity.getNumRealBuilding(iBuilding) == 0:
				return
		if CvUtil.myRandom(20, "doCityRuinsDecay") == 0:
				pCity.setNumRealBuilding(iBuilding, 0)
				iPlayer = pCity.getOwner()
				if gc.getPlayer(iPlayer).isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_RUINS_GONE", (pCity.getName(),)), None, 2,
								gc.getBuildingInfo(iBuilding).getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)


def doRevoltShrink(pCity):
		if pCity and not pCity.isNone():
				if pCity.getPopulation() > 1:
						if CvUtil.myRandom(4, "doRevoltShrink") == 1:
								pCity.changePopulation(-1)
								iPlayer = pCity.getOwner()
								pPlayer = gc.getPlayer(iPlayer)

								# Negative Zufriedenheit auf Grund anderer Bedingungen etwas zurücksetzen
								iHappiness = pCity.getExtraHappiness()
								if iHappiness < 0:
									pCity.changeExtraHappiness(1)

								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, False, 25, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_REVOLT_SHRINK", (pCity.getName(),)), "AS2D_REVOLTSTART",
														InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Techs/button_brandschatzen.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Stadtpop sinkt wegen Revolte (Zeile 4126)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								return True
		return False


def doPartisans(pCity, iPreviousOwner):
		# Seek Plots
		rebelPlotArray = []
		PartisanPlot2 = []
		iX = pCity.getX()
		iY = pCity.getY()
		for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
				loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
				if loopPlot is not None and not loopPlot.isNone() and not loopPlot.isUnit():
						if not loopPlot.isWater() and not loopPlot.isImpassable() and not loopPlot.isCity():
								if loopPlot.isHills():
										rebelPlotArray.append(loopPlot)
								else:
										PartisanPlot2.append(loopPlot)
		if not rebelPlotArray:
				rebelPlotArray = PartisanPlot2

		# Set Partisans
		if rebelPlotArray:
				pPreviousOwner = gc.getPlayer(iPreviousOwner)
				iThisTeam = pPreviousOwner.getTeam()
				team = gc.getTeam(iThisTeam)
				if team.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG4")) and pCity.canTrain(gc.getInfoTypeForString("UNIT_SCHILDTRAEGER"), 0, 0):
						iUnitType = gc.getInfoTypeForString("UNIT_SCHILDTRAEGER")
				elif team.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG2")) and pCity.canTrain(gc.getInfoTypeForString("UNIT_AXEMAN"), 0, 0):
						iUnitType = gc.getInfoTypeForString("UNIT_AXEMAN")
				elif team.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG")):
						iUnitType = gc.getInfoTypeForString("UNIT_AXEWARRIOR")
				else:
						iUnitType = gc.getInfoTypeForString("UNIT_WARRIOR")

				# Number of Partisans
				iAnzahl = CvUtil.myRandom(pCity.getPopulation()/2, "doPartisans") + 1
				iFighters = iAnzahl
				for _ in range(iAnzahl):
						pPlot = rebelPlotArray[CvUtil.myRandom(len(rebelPlotArray), "doPartisansPlot")]
						pUnit = pPreviousOwner.initUnit(iUnitType, pPlot.getX(), pPlot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
						iDamage = CvUtil.myRandom(50, "doPartisansDamage")
						pUnit.setDamage(iDamage, iPreviousOwner)

				# PAE V: Reservisten
				iAnzahl = pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"))
				pCity.setFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"), 0)
				iFighters += iAnzahl
				for _ in range(iAnzahl):
						pPlot = rebelPlotArray[CvUtil.myRandom(len(rebelPlotArray), "doPartisansReservists")]
						pUnit = pPreviousOwner.initUnit(iUnitType, pPlot.getX(), pPlot.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
						iDamage = CvUtil.myRandom(25, "doPartisansReservistsDamage")
						pUnit.setDamage(iDamage, iPreviousOwner)
						pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT1"), True)
						pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT2"), True)
						pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT3"), True)
						pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT4"), True)

				# PAE 7.24 Kultur des Vorbesitzers sinkt je Kaempfer wie beim Auswanderer um 1 durch Bevoelkerung, max 50 Prozent
				iPercent = min(50, 100 * iFighters / max(1, pCity.getPopulation()))
				# Stadt ohne Felder, sonst gibt die DLL wieder Feldkultur dazu
				pCity.changeCulture(iPreviousOwner, -(pCity.getCulture(iPreviousOwner) * iPercent / 100), 0)
				# Stadtfeld zaehlt fuer Loyalitaet und Aufstand
				pCityPlot = pCity.plot()
				pCityPlot.changeCulture(iPreviousOwner, -(pCityPlot.getCulture(iPreviousOwner) * iPercent / 100), 1)

				#iOwner = pCity.findHighestCulture()
#        if iPreviousOwner != -1 and iNewOwner != -1:
#          if not pPreviousOwner.isBarbarian() and pPreviousOwner.getNumCities() > 0:
#            if gc.getTeam(pPreviousOwner.getTeam()).isAtWar(gc.getPlayer(iNewOwner).getTeam()):
#              if gc.getNumEventTriggerInfos() > 0: # prevents mods that don't have events from getting an error
#                iEvent = CvUtil.findInfoTypeNum(gc.getEventTriggerInfo, gc.getNumEventTriggerInfos(),'EVENTTRIGGER_PARTISANS')
#                if iEvent != -1 and gc.getGame().isEventActive(iEvent) and pPreviousOwner.getEventTriggerWeight(iEvent) >= 0:
#                  triggerData = pPreviousOwner.initTriggeredData(iEvent, True, -1, pCity.getX(), pCity.getY(), iPreviousOwner, pCity.getID(), -1, -1, -1, -1)
# --- Ende Partisans -------------------------


def doCaptureSlaves(pCity, iNewOwner, iPreviousOwner):
		pPlayer = gc.getPlayer(iNewOwner)
		iTeam = pPlayer.getTeam()
		pTeam = gc.getTeam(iTeam)

		if pTeam.isHasTech(gc.getInfoTypeForString("TECH_ENSLAVEMENT")):
			iSlaves = CvUtil.myRandom(pCity.getPopulation() - 1, "doCaptureSlaves") + 1

			# Trait Aggressive: Popverlust bleibt gleich / loss of pop remains the same
			iSetPop = max(1, pCity.getPopulation() - iSlaves)
			pCity.setPopulation(iSetPop)

			# Trait Aggressive: Slaves * 2
			if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_AGGRESSIVE")) or pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_EROBERER")):
				iSlaves *= 2

			iUnit = gc.getInfoTypeForString("UNIT_SLAVE")
			pPlot = pCity.plot()
			for _ in range(iSlaves):
				pNewUnit = CvUtil.spawnUnit(iUnit, pPlot, pPlayer)
				pNewUnit.finishMoves()

			# PAE VII: Gebildete Sklaven
			if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MATHEMATICS")):
				bReligion = False
				for iReligion in L.LMonoReligions:
					if pCity.isHasReligion(iReligion):
						bReligion = True
				if bReligion or gc.getPlayer(iPreviousOwner).getCivilizationType() in L.LCivsWithSchools:
					iUnit = gc.getInfoTypeForString("UNIT_SLAVE_EDUCATED")
					# Chance: 100% + 1:4
					NewUnit = CvUtil.spawnUnit(iUnit, pPlot, pPlayer)
					NewUnit.finishMoves()
					iSlaves += 1
					iRand = CvUtil.myRandom(20, "doCaptureMoreEducatedSlaves")
					if iRand < 5:
						NewUnit = CvUtil.spawnUnit(iUnit, pPlot, pPlayer)
						NewUnit.finishMoves()
						iSlaves += 1

			if pPlayer.isHuman():
				if iSlaves == 1:
					CyInterface().addMessage(iNewOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_1", (0, 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
				else:
					CyInterface().addMessage(iNewOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_2", (iSlaves, 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
			if gc.getPlayer(iPreviousOwner).isHuman():
				if iSlaves == 1:
					CyInterface().addMessage(iPreviousOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_3", (pCity.getName(), 0)), None, 2, None, ColorTypes(7), 0, 0, False, False)
				else:
					CyInterface().addMessage(iPreviousOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_4", (pCity.getName(), iSlaves)), None, 2, None, ColorTypes(7), 0, 0, False, False)

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Stadt erobert (Zeile 3182)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

# Deportation von Stadteinwohnern (historisch: Assyrische Massendeportationen)


def doDeportation(pCity, iNewOwner, iPreviousOwner):
		pPlayer = gc.getPlayer(iNewOwner)
		# Einheit erstellen
		NewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_EMIGRANT"), pCity.plot(), pPlayer)

		# Kultur vergeben
		iCulture = pCity.findHighestCulture()
		if iCulture == -1:
				iCulture = iPreviousOwner
		CvUtil.addScriptData(NewUnit, "p", iCulture)

		# Einheit eine Religion geben
		PAE_Unit.setUnitReligion(NewUnit)
		NewUnit.finishMoves()

		# Versorger erstellen 33.3%
		if CvUtil.myRandom(10, "PAE_City:doDeportation Create Suppy Wagon") < 3:
				NewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_SUPPLY_WAGON"), pCity.plot(), pPlayer)
				PAE_Unit.initSupply(NewUnit)
				NewUnit.finishMoves()


def doSettledSlavesAndReservists(pCity):
		bRevolt = False
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		pTeam = gc.getTeam(pPlayer.getTeam())
		pCityPlot = pCity.plot()
		iCityPop = pCity.getPopulation()

		eSpecialistGlad = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
		eSpecialistHouse = gc.getInfoTypeForString("SPECIALIST_SLAVE")
		eSpecialistFood = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
		eSpecialistProd = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")

		eSpecialistReserve = gc.getInfoTypeForString("SPECIALIST_RESERVIST")
		#eSpecialistFreeCitizen = gc.getInfoTypeForString("SPECIALIST_CITIZEN2")

		iCityGlads = pCity.getFreeSpecialistCount(eSpecialistGlad)
		iCitySlavesHaus = pCity.getFreeSpecialistCount(eSpecialistHouse)
		iCitySlavesFood = pCity.getFreeSpecialistCount(eSpecialistFood)
		iCitySlavesProd = pCity.getFreeSpecialistCount(eSpecialistProd)
		iCitySlaves = iCitySlavesHaus + iCitySlavesFood + iCitySlavesProd
		iCitySlaves2 = 0  # Unsettled Slaves in city

		iCityReservists = pCity.getFreeSpecialistCount(eSpecialistReserve)

		# Wenn es Sklaven gibt = verschiedene Sterbensarten
		if iCitySlaves > 0 or iCityReservists > 0:
				# Sklaventyp aussuchen, aber es soll max. immer nur 1 Typ pro Stadt draufgehn
				iTyp = -1

				# Haussklave 4%
				if iCitySlavesHaus > 0:
						iChance = 4
						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
								iChance = 1
						elif pTeam.isHasTech(gc.getInfoTypeForString("TECH_PATRONAT")):
								iChance = 2
						if CvUtil.myRandom(100, "iCitySlavesHaus") < iChance:
								iTyp = 2
				# Feldsklave 6%
				if iCitySlavesFood > 0 and iTyp == -1:
						iChance = 6
						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
								iChance = 2
						elif pTeam.isHasTech(gc.getInfoTypeForString("TECH_EISENPFLUG")):
								iChance = 3
						if CvUtil.myRandom(100, "iCitySlavesFood") < iChance:
								iTyp = 0
				# Bergwerkssklave 8%
				if iCitySlavesProd > 0 and iTyp == -1:
						iChance = 8
						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
								iChance = 3
						elif pTeam.isHasTech(gc.getInfoTypeForString("TECH_MECHANIK")):
								iChance = 4
						if CvUtil.myRandom(100, "iCitySlavesProd") < iChance:
								iTyp = 1
				# Reservist 2%
				if iCityReservists > 0 and iTyp == -1:
						if CvUtil.myRandom(100, "iCityReservists") < 2:
								iTyp = 3

				# Reservisten
				if iTyp == 3:
						pCity.changeFreeSpecialistCount(eSpecialistReserve, -1)
						if pPlayer.isHuman():
								iRand = 1 + CvUtil.myRandom(9, "Reservisten")
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_DYING_RESERVIST_"+str(iRand), (pCity.getName(), "")), None, 2,
												",Art/Interface/MainScreen/CityScreen/Great_Engineer.dds,Art/Interface/Buttons/Warlords_Atlas_2.dds,7,6", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
				# Sklavensterben
				elif iTyp != -1:
						# PAE V: stehende Sklaven werden zugewiesen
						bErsatz = False
						iRangePlotUnits = pCityPlot.getNumUnits()
						for iUnit in range(iRangePlotUnits):
								pLoopUnit = pCityPlot.getUnit(iUnit)
								if pLoopUnit.getOwner() == iPlayer and pLoopUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SLAVE"):
										# pLoopUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
										pLoopUnit.kill(True, -1)  # RAMK_CTD
										bErsatz = True
										break

						# Feldsklaven
						if iTyp == 0:
								if not bErsatz:
										pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
										iCitySlavesFood -= 1
								if pPlayer.isHuman():
										iRand = 1 + CvUtil.myRandom(16, "Feldsklaven")
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SLAVES_FELD_"+str(iRand), (pCity.getName(), "")),
														None, 2, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

						# Bergwerkssklaven
						elif iTyp == 1:
								if not bErsatz:
										pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
										iCitySlavesProd -= 1
								if pPlayer.isHuman():
										iRand = 1 + CvUtil.myRandom(20, "Bergwerkssklaven")
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SLAVES_MINE_"+str(iRand), (pCity.getName(), "")),
														None, 2, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

						# Haussklaven
						elif iTyp == 2:
								# A) Standard Sklavensterben
								# B) Tech Patronat: Hausklaven werden freie Buerger
								iRand = 0
								# if pTeam.isHasTech(gc.getInfoTypeForString("TECH_PATRONAT")):
								#    iRand = 2

								# Dying
								if CvUtil.myRandom(iRand, "Haussklaven1") == 0:
										if not bErsatz:
												pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
												iCitySlavesHaus -= 1
										if pPlayer.isHuman():
												iRand = 1 + CvUtil.myRandom(14, "Haussklaven2")
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SLAVES_HAUS_"+str(iRand), (pCity.getName(), "")),
																None, 2, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
								# Patronat
								# else:
								#    bErsatz = False
								#    pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
								#    iCitySlavesHaus -= 1
								#    pCity.changeFreeSpecialistCount(eSpecialistFreeCitizen, +1)  # SPECIALIST_CITIZEN2
								#    if pPlayer.isHuman():
								#        iRand = 1 + CvUtil.myRandom(2, "Haussklaven3")
								#        CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SLAVES_PATRONAT_"+str(iRand), (pCity.getName(), "")), None, 2, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(8), pCity.getX(), pCity.getY(), True, True)

						if bErsatz:
								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SLAVES_ERSATZ", ("",)), None, 2,
														"Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
						else:
								# Gesamtsumme aendern
								iCitySlaves -= 1

		# Wenns mehr Sklaven als Einwohner gibt = Revolte
		if iCitySlaves + iCityGlads > iCityPop:
				# Calc factor
				iChance = (iCitySlaves + iCityGlads - iCityPop) * 10

				# rebel bonus when unhappy
				if pCity.happyLevel() < pCity.unhappyLevel(0):
						iChance += 25
				# Units that prevent a revolt
				iPromoHero = gc.getInfoTypeForString('PROMOTION_HERO')
				iRangePlotUnits = pCityPlot.getNumUnits()
				for iUnit in range(iRangePlotUnits):
						pLoopUnit = pCityPlot.getUnit(iUnit)
						if pLoopUnit.isHasPromotion(iPromoHero):
								iChance -= 25
						elif pLoopUnit.isMilitaryHappiness():
								iChance -= 2
						elif pLoopUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SLAVE"):
								iCitySlaves2 += 1
								iChance += 2
				# Buildings that prevent a revolt
				iBuilding = gc.getInfoTypeForString('BUILDING_AMPHITHEATER')
				if pCity.isHasBuilding(iBuilding):
						iChance -= 5
				iBuilding = gc.getInfoTypeForString('BUILDING_CIRCUS')
				if pCity.isHasBuilding(iBuilding):
						iChance -= 5
				# Civics that promotes/prevents a revolt
				if pPlayer.isCivic(14):
						iChance += 5
				if pPlayer.isCivic(15):
						iChance += 5
				if pPlayer.isCivic(16) or pPlayer.isCivic(17):
						iChance -= 5

				if iChance > 0:
						iRand = CvUtil.myRandom(100, "SKLAVENAUFSTAND")
						# Lets rebell
						if iRand < iChance:
								if iPlayer == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound('AS2D_REVOLTSTART')

								# Einen guenstigen Plot auswaehlen
								rebelPlotArray = []
								rebelPlotArrayB = []
								for i in range(3):
										for j in range(3):
												loopPlot = gc.getMap().plot(pCity.getX() + i - 1, pCity.getY() + j - 1)
												if loopPlot is not None and not loopPlot.isNone() and not loopPlot.isUnit():
														if loopPlot.getOwner() == iPlayer:
																if loopPlot.isHills():
																		rebelPlotArray.append(loopPlot)
																if not loopPlot.isWater() and not loopPlot.isImpassable() and not loopPlot.isCity():
																		rebelPlotArrayB.append(loopPlot)

								if not rebelPlotArray:
										rebelPlotArray = rebelPlotArrayB

								# es kann rebelliert werden
								if rebelPlotArray:
										bRevolt = True
										# pruefen ob es einen Vorbesitzer fuer diese Stadt gibt
										iPreviousOwner = pCity.findHighestCulture()
										barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
										if iPlayer != iPreviousOwner and iPreviousOwner != -1:
												if gc.getTeam(pPlayer.getTeam()).isAtWar(gc.getPlayer(iPreviousOwner).getTeam()):
														barbPlayer = gc.getPlayer(iPreviousOwner)

										# Unsettled slaves
										iNumRebels2 = 0
										if iCitySlaves2 > 0:
												iNumRebels2 = CvUtil.myRandom(iCitySlaves2 - 1, "Unsettled slaves2") + 1
												iDone = 0
												iRangePlotUnits = pCityPlot.getNumUnits()
												for iUnit in range(iRangePlotUnits):
														pLoopUnit = pCityPlot.getUnit(iUnit)
														if iDone < iNumRebels2 and pLoopUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SLAVE"):
																# pLoopUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pLoopUnit.kill(True, -1)  # RAMK_CTD
																iDone += 1

										iNumRebels = 0
										# 7.19.2: auch fuer Sklaven-Einheiten ohne angesiedelte Sklaven
										iUnitType = PAE_Barbaren.getPartisan(pPlayer)
										# SLAVE REVOLT (SKLAVENAUFSTAND)
										if iCitySlaves > iCityGlads and iCitySlaves > 0:
												# Settled slaves
												iNumRebels = CvUtil.myRandom(iCitySlaves - 1, "Settled slaves") + 1
												iNumRebTmp = iNumRebels
												# Zuerst Feldsklaven
												if iNumRebTmp >= iCitySlavesFood:
														pCity.setFreeSpecialistCount(eSpecialistFood, 0)
														iNumRebTmp -= iCitySlavesFood
												else:
														pCity.changeFreeSpecialistCount(eSpecialistFood, iNumRebTmp * (-1))
														iNumRebTmp = 0
												# Dann Bergwerkssklaven
												if iNumRebTmp >= iCitySlavesProd and iNumRebTmp > 0:
														pCity.setFreeSpecialistCount(eSpecialistProd, 0)
														iNumRebTmp -= iCitySlavesProd
												else:
														pCity.changeFreeSpecialistCount(eSpecialistProd, iNumRebTmp * (-1))
														iNumRebTmp = 0
												# Der Rest Haussklaven
												if iNumRebTmp >= iCitySlavesHaus and iNumRebTmp > 0:
														pCity.setFreeSpecialistCount(eSpecialistHouse, 0)
														# iNumRebTmp -= iCitySlavesHaus
												else:
														pCity.changeFreeSpecialistCount(eSpecialistHouse, iNumRebTmp * (-1))
														# iNumRebTmp = 0

										# GLADIATOR REVOLT (GLADIATORENAUFSTAND)
										elif iCityGlads > 0:
												iUnitType = gc.getInfoTypeForString("UNIT_GLADIATOR")
												# Settled gladiators
												iNumRebels = CvUtil.myRandom(iCityGlads - 1, "Settled gladiators")+1
												pCity.changeFreeSpecialistCount(eSpecialistGlad, iNumRebels * (-1))

										iNumRebels += iNumRebels2

										if iNumRebels:
												for _ in range(iNumRebels):
														iPlot = CvUtil.myRandom(len(rebelPlotArray), "rebelPlotArray")
														NewUnit = barbPlayer.initUnit(iUnitType, rebelPlotArray[iPlot].getX(), rebelPlotArray[iPlot].getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
														NewUnit.setImmobileTimer(1)
												# ***TEST***
												#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Rebell erstellt",iNumRebels)), None, 2, None, ColorTypes(10), 0, 0, False, False)

												# City Defender damage
												# PAE 7.24 hoechstens 3 Runden Aufruhr, vorher ohne Obergrenze
												doCityRevolt(pCity, min(3, iNumRebels + 1))

												iRangeMaxPlayers = gc.getMAX_PLAYERS()
												for iLoopPlayer in range(iRangeMaxPlayers):
														pLoopPlayer = gc.getPlayer(iLoopPlayer)
														iLoopTeam = pLoopPlayer.getTeam()
														pLoopTeam = gc.getTeam(iLoopTeam)
														if pLoopTeam.isHasMet(pPlayer.getTeam()) and pLoopPlayer.isHuman():
																if iLoopPlayer == iPlayer:
																		iColor = 7
																else:
																		iColor = 10
																if iNumRebels == 1:
																		CyInterface().addMessage(iLoopPlayer, True, 8, CyTranslator().getText("TXT_KEY_REBELL_REVOLT_ONE", (pCity.getName(), pPlayer.getCivilizationAdjective(1), iNumRebels)),
																						None, InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(iColor), pCity.getX(), pCity.getY(), True, True)
																else:
																		CyInterface().addMessage(iLoopPlayer, True, 8, CyTranslator().getText("TXT_KEY_REBELL_REVOLT", (pCity.getName(), pPlayer.getCivilizationAdjective(1), iNumRebels)),
																						None, InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Units/button_slave.dds", ColorTypes(iColor), pCity.getX(), pCity.getY(), True, True)

						# KI soll Stadtsklaven freistellen 1:4
						elif not pPlayer.isHuman():
								if CvUtil.myRandom(4, "Stadtsklaven freistellen") == 1:
										PAE_Sklaven.doAIReleaseSlaves(pCity)

		# Sklaven oder Gladiatoren: sobald das Christentum entdeckt wurde -> 2%
		iReligion = gc.getInfoTypeForString("RELIGION_CHRISTIANITY")
		# PAE 7.23: nur in Staedten mit Christentum
		if not bRevolt and pCity.isHasReligion(iReligion) and PAE_Christen.canSpreadChristentumOverall():
				if pPlayer.getStateReligion() != iReligion:

						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HERESY")): 
							iChance = 1
						else: 
							iChance = 2
		
						iRand = CvUtil.myRandom(75, "ChristentumSklavenRevolte")
						if iRand < iChance:
								# City Defender damage
								doCityRevolt(pCity, 2)
								bRevolt = True
								# Message to players
								iRangeMaxPlayers = gc.getMAX_PLAYERS()
								for iLoopPlayer in range(iRangeMaxPlayers):
										pLoopPlayer = gc.getPlayer(iLoopPlayer)
										iLoopTeam = pLoopPlayer.getTeam()
										pLoopTeam = gc.getTeam(iLoopTeam)
										if pLoopTeam.isHasMet(pPlayer.getTeam()) and pLoopPlayer.isHuman():
												if iLoopPlayer == iPlayer:
														iColor = 7
												else:
														iColor = 10
												CyInterface().addMessage(iLoopPlayer, True, 8, CyTranslator().getText("TXT_KEY_REVOLT_CHRISTIANS", (pCity.getName(), pPlayer.getCivilizationAdjective(1))), None,
																InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Actions/button_kreuz.dds", ColorTypes(iColor), pCity.getX(), pCity.getY(), True, True)

								# 1 settled Slave (Slave or gladiator) gets killed
								if iCitySlaves > 0 or iCityGlads > 0:
										bChristSlaves = False
										if iCitySlaves > 0 and iCityGlads > 0:
												iRand = CvUtil.myRandom(2, "1 settled Slave (Slave or gladiator) gets killed")
												bChristSlaves = (iRand == 0)  # 0 = Slaves, 1 = Glads
										else:
												bChristSlaves = (iCitySlaves > 0)  # either slaves or glads

										if bChristSlaves:
												if iCitySlavesHaus > 0 and iCitySlavesFood > 0 and iCitySlavesProd > 0:
														iRand = CvUtil.myRandom(3, "bChristSlaves")
														if iRand == 1:
																pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
														elif iRand == 2:
																pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
														else:
																pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
												elif iCitySlavesHaus > 0 and iCitySlavesFood > 0:
														iRand = CvUtil.myRandom(2, "bChristSlaves2")
														if iRand == 1:
																pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
														else:
																pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
												elif iCitySlavesHaus > 0 and iCitySlavesProd > 0:
														iRand = CvUtil.myRandom(2, "bChristSlaves3")
														if iRand == 1:
																pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
														else:
																pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)
												elif iCitySlavesFood > 0 and iCitySlavesProd > 0:
														iRand = CvUtil.myRandom(2, "bChristSlaves4")
														if iRand == 1:
																pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
														else:
																pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
												elif iCitySlavesFood > 0:
														pCity.changeFreeSpecialistCount(eSpecialistFood, -1)
												elif iCitySlavesProd > 0:
														pCity.changeFreeSpecialistCount(eSpecialistProd, -1)
												else:
														pCity.changeFreeSpecialistCount(eSpecialistHouse, -1)

												if pPlayer.isHuman():
														CyInterface().addMessage(iPlayer, True, 8, CyTranslator().getText("TXT_KEY_REVOLT_CHRISTIANS_1_SLAVE", (pCity.getName(), )),
																		None, 2, "Art/Interface/Buttons/Actions/button_kreuz.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
										else:
												pCity.changeFreeSpecialistCount(eSpecialistGlad, -1)
												if pPlayer.isHuman():
														CyInterface().addMessage(iPlayer, True, 8, CyTranslator().getText("TXT_KEY_REVOLT_CHRISTIANS_1_GLAD", (pCity.getName(), )),
																		None, 2, "Art/Interface/Buttons/Actions/button_kreuz.dds", ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

		# Christentum kommt in die Stadt 5%
		if iCitySlaves > 0 and not bRevolt:
				iReligion = gc.getInfoTypeForString("RELIGION_CHRISTIANITY")
				if PAE_Christen.canSpreadChristentumOverall():
						iRand = CvUtil.myRandom(20, "RELIGION_CHRISTIANITY")
						if iRand == 1:
								if not pCity.isHasReligion(iReligion) and PAE_Christen.canSpreadReligion(pCity, iReligion):
										pCity.setHasReligion(iReligion, 1, 1, 0)
										if pPlayer.isHuman():
												CyInterface().addMessage(iPlayer, True, 8, CyTranslator().getText("TXT_KEY_SLAVES_SPREAD_CHRISTIANITY", (pCity.getName(), )),
																None, 2, "Art/Interface/Buttons/Actions/button_kreuz.dds", ColorTypes(13), pCity.getX(), pCity.getY(), True, True)


def doMissionaryForCivs(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		pCity = None
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				# find first valid city
				if not loopCity.isNone() and loopCity.getOwner() == pPlayer.getID():
						pCity = loopCity
						break
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		if pCity:
				# # -- Nordischer Missionar fuer Germanen/Vandalen
				# if gc.getGame().getGameTurnYear() == -2250:
				# Civ = gc.getInfoTypeForString("CIVILIZATION_GERMANEN")
				# iRel = gc.getInfoTypeForString("RELIGION_NORDIC")
				# #if gc.getGame().isReligionFounded(iRel):
				# if pPlayer.getCivilizationType() == Civ and pPlayer.getStateReligion() != iRel:
				# iUnitType = gc.getInfoTypeForString("UNIT_NORDIC_MISSIONARY")
				# pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_MISSIONARY, DirectionTypes.DIRECTION_SOUTH)
				# if (pPlayer.isHuman()):
				# popupInfo = CyPopupInfo()
				# popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
				# popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_GALLIEN_MISSIONAR",("", )))
				# popupInfo.addPopup(iPlayer)

				# -- Griechischer Missionar fuer Rom
				if gc.getGame().getGameTurnYear() == -1200:
						iRel = gc.getInfoTypeForString("RELIGION_GREEK")
						if gc.getGame().isReligionFounded(iRel):
								if pPlayer.getStateReligion() != iRel:
										CivArray = [gc.getInfoTypeForString("CIVILIZATION_ROME"),gc.getInfoTypeForString("CIVILIZATION_ETRUSCANS")]
										if pPlayer.getCivilizationType() in CivArray:
												iUnitType = gc.getInfoTypeForString("UNIT_GREEK_MISSIONARY")
												pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_MISSIONARY, DirectionTypes.DIRECTION_SOUTH)
												if pPlayer.isHuman():
														# Dies soll doppelte Popups in PB-Spielen vermeiden.
														if iPlayer == gc.getGame().getActivePlayer():
																popupInfo = CyPopupInfo()
																popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
																popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_ROM_MISSIONAR", ("", )))
																popupInfo.addPopup(iPlayer)

				# #-- Aegyptischer Missionar fuer Nubien
				# if gc.getGame().getGameTurnYear() == -3000:
						# Civ = gc.getInfoTypeForString("CIVILIZATION_NUBIA")
						# iRel = gc.getInfoTypeForString("RELIGION_EGYPT")
						# #if gc.getGame().isReligionFounded(iRel):
						# if pPlayer.getCivilizationType() == Civ and pPlayer.getStateReligion() != iRel:
								# iUnitType = gc.getInfoTypeForString("UNIT_EGYPT_MISSIONARY")
								# pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_MISSIONARY, DirectionTypes.DIRECTION_SOUTH)
								# if pPlayer.isHuman():
										# popupInfo = CyPopupInfo()
										# popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										# popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_EGYPT_MISSIONAR",("", )))
										# popupInfo.addPopup(iPlayer)


def catchGreatPeople(pCity, iNewOwner, iPreviousOwner, bAssimilation):
		"""# --- gets captured: 50 % | can flee: 40 % | get killed: 10 %"""
		pNewOwner = gc.getPlayer(iNewOwner)
		pPreviousOwner = gc.getPlayer(iPreviousOwner)
		pCityPlot = pCity.plot()
		lUnits = [
				[gc.getInfoTypeForString("UNIT_PROPHET"), 3, 3, 3],
				[gc.getInfoTypeForString("UNIT_ARTIST"), 3, 3, 3],
				[gc.getInfoTypeForString("UNIT_SCIENTIST"), 3, 3, 3],
				[gc.getInfoTypeForString("UNIT_MERCHANT"), 3, 3, 3],
				[gc.getInfoTypeForString("UNIT_ENGINEER"), 3, 3, 4],
				[gc.getInfoTypeForString("UNIT_GREAT_GENERAL"), 11, 3, 10],
				[gc.getInfoTypeForString("UNIT_GREAT_SPY"), 4, 3, 4],
		]
		lSpecialists = [
				gc.getInfoTypeForString("SPECIALIST_GREAT_PRIEST"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_ARTIST"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_SCIENTIST"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_MERCHANT"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_ENGINEER"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_GENERAL"),
				gc.getInfoTypeForString("SPECIALIST_GREAT_SPY")
		]
		numGPTypes = len(lUnits)
		if bAssimilation:
				#lNumGP = [0] * numGPTypes
				return
		else:
				lNumGP = [
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_PRIEST")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_ARTIST")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_SCIENTIST")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_MERCHANT")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_ENGINEER")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_GENERAL")),
						pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GREAT_SPY"))
				]
				# guenstigen Plot aussuchen
				# mit pCityPlot.getNearestLandPlot() ist es sonst immer der gleiche
				fleePlotArray = []
				iX = pCity.getX()
				iY = pCity.getY()
				for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
						loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
						if loopPlot is not None and not loopPlot.isNone() and not loopPlot.isCity():
								if not loopPlot.isPeak() and not loopPlot.isWater():
										if loopPlot.getNumUnits() > 0:
												iRange = loopPlot.getNumUnits()
												for n in range(iRange):
														if loopPlot.getUnit(n).getOwner() == iPreviousOwner:
																fleePlotArray.append(loopPlot)
																break
										else:
												fleePlotArray.append(loopPlot)

		bText = pNewOwner.isHuman()
		iNumFleePlots = len(fleePlotArray)
		bAlive = pPreviousOwner.isAlive()
		for i in range(numGPTypes):
				iCityGP = lNumGP[i]
				lUnit = lUnits[i]
				iNewUnit = lUnit[0]
				for _ in range(iCityGP):
						iRand = CvUtil.myRandom(10, "catchGreatPeople")
						if iRand < 5:
								NewUnit = CvUtil.spawnUnit(iNewUnit, pCityPlot, pNewOwner)
								NewUnit.finishMoves()
								if bText:
										iRand = 1 + CvUtil.myRandom(lUnit[1], "TXT_KEY_MESSAGE_CATCH_GP")
										text = CyTranslator().getText("TXT_KEY_MESSAGE_CATCH_GP"+str(i+1)+"_"+str(iRand), (0, 0))
										CyInterface().addMessage(iNewOwner, True, 10, text, None, 2, None, ColorTypes(14), 0, 0, False, False)
						else:
								bFlee = False
								if iRand < 9 and bAlive:
										if iNumFleePlots != 0:
												iJump2Plot = CvUtil.myRandom(iNumFleePlots, "catchGreatPeopleFleePlot")
												CvUtil.spawnUnit(iNewUnit, fleePlotArray[iJump2Plot], pPreviousOwner)
												bFlee = True
										else:
												# PAE 7.24 Stadt umstellt: naechstes erlaubtes Feld statt Stadtfeld, ohne Feld stirbt die Einheit
												NewUnit = CvUtil.spawnUnit(iNewUnit, pCityPlot, pPreviousOwner)
												bFlee = NewUnit.jumpToNearestValidPlot()
								if bText and bFlee:
										iRand = 1 + CvUtil.myRandom(lUnit[2], "TXT_KEY_MESSAGE_FLEE_GP")
										text = CyTranslator().getText("TXT_KEY_MESSAGE_FLEE_GP"+str(i+1)+"_"+str(iRand), (0, 0))
										CyInterface().addMessage(iNewOwner, True, 10, text, None, 2, None, ColorTypes(7), 0, 0, False, False)
								elif bText:
										iRand = 1 + CvUtil.myRandom(lUnit[3], "TXT_KEY_MESSAGE_UNCATCH_GP")
										text = CyTranslator().getText("TXT_KEY_MESSAGE_UNCATCH_GP"+str(i+1)+"_"+str(iRand), (0, 0))
										CyInterface().addMessage(iNewOwner, True, 10, text, None, 2, None, ColorTypes(7), 0, 0, False, False)

				# Specialists entfernen
				pCity.setFreeSpecialistCount(lSpecialists[i], 0)


def correctCityBuildings(pCity, pPlayer, pPreviousOwner):
		# Provinzpalast und Praefectur muss raus, Bischofssitz kann bleiben
		# wuerd es nicht reichen, die Eroberungswahrscheinlichkeit auf 0 zu stellen? -> nicht bei Renegade
		iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
		if pCity.isHasBuilding(iBuilding):
				pCity.setNumRealBuilding(iBuilding, 0)
		iBuilding = gc.getInfoTypeForString("BUILDING_PRAEFECTUR")
		if pCity.isHasBuilding(iBuilding):
				pCity.setNumRealBuilding(iBuilding, 0)
		# Spezialgebaeude muessen raus, weil nicht die Building_X erobert werden, sondern die BuildingClass_X !!!
		for i in range(9):
				iBuilding = gc.getCivilizationInfo(pPlayer.getCivilizationType()).getCivilizationBuildings(gc.getInfoTypeForString("BUILDINGCLASS_SPECIAL"+str(i+1)))
				if iBuilding is not None and iBuilding != -1:
						if pCity.isHasBuilding(iBuilding):
								pCity.setNumRealBuilding(iBuilding, 0)
		# Palisade - Stadtmauer - Hohe/Breite Mauern
		iBuildingPalisade = gc.getInfoTypeForString("BUILDING_PALISADE")
		# prereq: BUILDINGCLASS_PALISADE
		iBuildingWalls1 = gc.getInfoTypeForString("BUILDING_WALLS")
		iBuildingWalls2 = gc.getInfoTypeForString("BUILDING_OPPIDUM")
		# prereq: BUILDINGCLASS_WALLS
		iBuildingHighWalls1 = gc.getInfoTypeForString("BUILDING_HIGH_WALLS")
		iBuildingHighWalls2 = gc.getInfoTypeForString("BUILDING_CELTIC_DUN")
		iBuildingHighWalls3 = gc.getInfoTypeForString("BUILDING_HIGH_WALLS_GRECO")
		if pCity.isHasBuilding(iBuildingHighWalls1) or pCity.isHasBuilding(iBuildingHighWalls2) or pCity.isHasBuilding(iBuildingHighWalls3):
				if not pCity.isHasBuilding(iBuildingWalls1) and not pCity.isHasBuilding(iBuildingWalls2):
						iBuilding = gc.getCivilizationInfo(pPreviousOwner.getCivilizationType()).getCivilizationBuildings(gc.getInfoTypeForString("BUILDINGCLASS_WALLS"))
						pCity.setNumRealBuilding(iBuilding, 1)
		if pCity.isHasBuilding(iBuildingWalls1) or pCity.isHasBuilding(iBuildingWalls2):
				if not pCity.isHasBuilding(iBuildingPalisade):
						pCity.setNumRealBuilding(iBuildingPalisade, 1)

		# Handelsstrasse (wird bei onCityAcquired leider entfernt)
		bSetTradeRoad = False
		iTradeRoad = gc.getInfoTypeForString("ROUTE_TRADE_ROAD")
		iBuilding = gc.getInfoTypeForString("BUILDING_HANDELSZENTRUM")
		if pCity.isHasBuilding(iBuilding):
				bSetTradeRoad = True
		else:
				iX = pCity.plot().getX()
				iY = pCity.plot().getY()
				for i in range(3):
						for j in range(3):
								loopPlot = gc.getMap().plot(iX + i - 1, iY + j - 1)
								if not loopPlot.isNone():
										if loopPlot.getRouteType() == iTradeRoad:
												bSetTradeRoad = True
												break
						if bSetTradeRoad:
								break
		if bSetTradeRoad:
				pCity.plot().setRouteType(iTradeRoad)


def doFreeTechMissionary(iTechType, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)

		# Religionen
		lTechs = {
				gc.getInfoTypeForString("TECH_RELIGION_NORDIC"): gc.getInfoTypeForString("UNIT_NORDIC_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_CELTIC"): gc.getInfoTypeForString("UNIT_CELTIC_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_SUMER"): gc.getInfoTypeForString("UNIT_SUMER_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_GREEK"): gc.getInfoTypeForString("UNIT_GREEK_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_EGYPT"): gc.getInfoTypeForString("UNIT_EGYPT_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_PHOEN"): gc.getInfoTypeForString("UNIT_PHOEN_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_HINDU"): gc.getInfoTypeForString("UNIT_HINDU_MISSIONARY"),
				gc.getInfoTypeForString("TECH_RELIGION_ROME"): gc.getInfoTypeForString("UNIT_ROME_MISSIONARY"),
				gc.getInfoTypeForString("TECH_DUALISMUS"): gc.getInfoTypeForString("UNIT_ZORO_MISSIONARY"),
				gc.getInfoTypeForString("TECH_FRUCHTBARKEIT"): gc.getInfoTypeForString("UNIT_EXECUTIVE_2"),
				gc.getInfoTypeForString("TECH_SENSE"): gc.getInfoTypeForString("UNIT_EXECUTIVE_3"),
				gc.getInfoTypeForString("TECH_GLADIATOR"): gc.getInfoTypeForString("UNIT_EXECUTIVE_5"),
				#gc.getInfoTypeForString("TECH_COLONIZATION"): gc.getInfoTypeForString("UNIT_SETTLER"),
		}

		# PAE VII: also for Team MP Games
		iTeam = pPlayer.getTeam()
		iRange = gc.getMAX_PLAYERS()
		for i in range(iRange):
			pPlayer = gc.getPlayer(i)
			iOtherTeam = pPlayer.getTeam()
			if iTeam == iOtherTeam:

				# Einheit erstellen
				try:
						iUnit = lTechs[iTechType]
						# Zufallsstadt auswaehlen
						lCities = []
						(loopCity, pIter) = pPlayer.firstCity(False)
						while loopCity:
								if not loopCity.isNone() and loopCity.getOwner() == i: # only valid cities
										lCities.append(loopCity)
								(loopCity, pIter) = pPlayer.nextCity(pIter, False)

						if lCities:
								iRandCity = lCities[CvUtil.myRandom(len(lCities), "doFreeTechMissionary")]
								if iUnit == gc.getInfoTypeForString("UNIT_SETTLER"): 
										iUnitAIType = UnitAITypes.UNITAI_SETTLE
								else: 
										iUnitAIType = UnitAITypes.UNITAI_MISSIONARY
								NewUnit = pPlayer.initUnit(iUnit, iRandCity.getX(), iRandCity.getY(), iUnitAIType, DirectionTypes.DIRECTION_SOUTH)

								# Matriarchist
								if iTechType == gc.getInfoTypeForString("TECH_FRUCHTBARKEIT"):
										# Verschiedene Gottesanbeter
										lCivs = {
												gc.getInfoTypeForString("CIVILIZATION_CELT"): "TXT_KEY_UNIT_MATRIACHAT_CELTS",
												gc.getInfoTypeForString("CIVILIZATION_GERMANEN"): "TXT_KEY_UNIT_MATRIACHAT_GERMAN",
												gc.getInfoTypeForString("CIVILIZATION_GOTEN"): "TXT_KEY_UNIT_MATRIACHAT_GERMAN",
												gc.getInfoTypeForString("CIVILIZATION_ROME"): "TXT_KEY_UNIT_MATRIACHAT_ROME",
												gc.getInfoTypeForString("CIVILIZATION_GREECE"): "TXT_KEY_UNIT_MATRIACHAT_GREEK",
												gc.getInfoTypeForString("CIVILIZATION_ATHENS"): "TXT_KEY_UNIT_MATRIACHAT_GREEK",
												gc.getInfoTypeForString("CIVILIZATION_THEBAI"): "TXT_KEY_UNIT_MATRIACHAT_GREEK",
												gc.getInfoTypeForString("CIVILIZATION_SPARTA"): "TXT_KEY_UNIT_MATRIACHAT_GREEK",
												gc.getInfoTypeForString("CIVILIZATION_EGYPT"): "TXT_KEY_UNIT_MATRIACHAT_EGYPT",
												gc.getInfoTypeForString("CIVILIZATION_CARTHAGE"): "TXT_KEY_UNIT_MATRIACHAT_PHOEN",
												gc.getInfoTypeForString("CIVILIZATION_PHON"): "TXT_KEY_UNIT_MATRIACHAT_PHOEN",
												gc.getInfoTypeForString("CIVILIZATION_ILLYRIA"): "TXT_KEY_UNIT_MATRIACHAT_ILLYRIA",
												gc.getInfoTypeForString("CIVILIZATION_BABYLON"): "TXT_KEY_UNIT_MATRIACHAT_BABYLON",
												gc.getInfoTypeForString("CIVILIZATION_SUMERIA"): "TXT_KEY_UNIT_MATRIACHAT_SUMER",
												gc.getInfoTypeForString("CIVILIZATION_HETHIT"): "TXT_KEY_UNIT_MATRIACHAT_HITTI",
												gc.getInfoTypeForString("CIVILIZATION_PERSIA"): "TXT_KEY_UNIT_MATRIACHAT_PERSIA",
												gc.getInfoTypeForString("CIVILIZATION_BERBER"): "TXT_KEY_UNIT_MATRIACHAT_BERBER",
												gc.getInfoTypeForString("CIVILIZATION_NUMIDIA"): "TXT_KEY_UNIT_MATRIACHAT_BERBER",
												gc.getInfoTypeForString("CIVILIZATION_IBERER"): "TXT_KEY_UNIT_MATRIACHAT_IBERIA",
												gc.getInfoTypeForString("CIVILIZATION_DAKER"): "TXT_KEY_UNIT_MATRIACHAT_DACIA",
												gc.getInfoTypeForString("CIVILIZATION_SKYTHEN"): "TXT_KEY_UNIT_MATRIACHAT_SCYTHS",
										}
										# Verschiedene Gottesanbeter
										try:
												text = CyTranslator().getText(lCivs[pPlayer.getCivilizationType()], ("",))
												text = text + " " + CyTranslator().getText("TXT_KEY_UNIT_KULT_FOLLOWER", ("",))
												NewUnit.setName(text)
										except KeyError:
												pass

								# Kybele/Cybele
								elif iTechType == gc.getInfoTypeForString("TECH_SENSE"):
										# PAE 7.19.1: kein zweiter Kultist mehr, die erste Ansiedlung gelingt immer (CvUnit::spreadCorporation)
										pass

								# Heroenkultist
								elif iTechType == gc.getInfoTypeForString("TECH_GLADIATOR"):
										lCivs = {
												gc.getInfoTypeForString("CIVILIZATION_CELT"): "TXT_KEY_UNIT_HEROEN_CELTS",
												gc.getInfoTypeForString("CIVILIZATION_GERMANEN"): "TXT_KEY_UNIT_HEROEN_GERMAN",
												gc.getInfoTypeForString("CIVILIZATION_GOTEN"): "TXT_KEY_UNIT_HEROEN_GERMAN",
												gc.getInfoTypeForString("CIVILIZATION_ROME"): "TXT_KEY_UNIT_HEROEN_ROME",
												gc.getInfoTypeForString("CIVILIZATION_GREECE"): "TXT_KEY_UNIT_HEROEN_ROME",
												gc.getInfoTypeForString("CIVILIZATION_ATHENS"): "TXT_KEY_UNIT_HEROEN_ROME",
												gc.getInfoTypeForString("CIVILIZATION_THEBAI"): "TXT_KEY_UNIT_HEROEN_ROME",
												gc.getInfoTypeForString("CIVILIZATION_SPARTA"): "TXT_KEY_UNIT_HEROEN_ROME",
												gc.getInfoTypeForString("CIVILIZATION_EGYPT"): "TXT_KEY_UNIT_HEROEN_EGYPT",
												gc.getInfoTypeForString("CIVILIZATION_CARTHAGE"): "TXT_KEY_UNIT_HEROEN_PHOEN",
												gc.getInfoTypeForString("CIVILIZATION_PHON"): "TXT_KEY_UNIT_HEROEN_PHOEN",
												gc.getInfoTypeForString("CIVILIZATION_ILLYRIA"): "TXT_KEY_UNIT_HEROEN_PHOEN",
												gc.getInfoTypeForString("CIVILIZATION_BABYLON"): "TXT_KEY_UNIT_HEROEN_BABYLON",
												gc.getInfoTypeForString("CIVILIZATION_SUMERIA"): "TXT_KEY_UNIT_HEROEN_SUMER",
												gc.getInfoTypeForString("CIVILIZATION_HETHIT"): "TXT_KEY_UNIT_HEROEN_HITTI",
												gc.getInfoTypeForString("CIVILIZATION_PERSIA"): "TXT_KEY_UNIT_HEROEN_PERSIA",
										}
										# Verschiedene Gottesanbeter
										try:
												text = CyTranslator().getText(lCivs[pPlayer.getCivilizationType()], ("",))
												text = text + " " + CyTranslator().getText("TXT_KEY_UNIT_KULT_FOLLOWER", ("",))
												NewUnit.setName(text)
										except KeyError:
												pass

				except KeyError:
						pass


def doFreeTechSettler(iTechType, pPlayer):
		lSettlerCivs = [
				gc.getInfoTypeForString("CIVILIZATION_CARTHAGE"),
				gc.getInfoTypeForString("CIVILIZATION_PHON"),
				gc.getInfoTypeForString("CIVILIZATION_GREECE"),
				gc.getInfoTypeForString("CIVILIZATION_ATHENS"),
				gc.getInfoTypeForString("CIVILIZATION_THEBAI"),
				gc.getInfoTypeForString("CIVILIZATION_SPARTA"),
				gc.getInfoTypeForString("CIVILIZATION_MACEDONIA"),
				gc.getInfoTypeForString("CIVILIZATION_PERSIA"),
				gc.getInfoTypeForString("CIVILIZATION_BABYLON"),
				gc.getInfoTypeForString("CIVILIZATION_ASSYRIA"),
				gc.getInfoTypeForString("CIVILIZATION_ISRAEL"),
				gc.getInfoTypeForString("CIVILIZATION_LYDIA"),
				gc.getInfoTypeForString("CIVILIZATION_INDIA"),
				gc.getInfoTypeForString("CIVILIZATION_ROME")
		]
		lSettlerTechs = [
				gc.getInfoTypeForString("TECH_GEOMETRIE"),
				gc.getInfoTypeForString("TECH_SCHIFFSBAU"),
				gc.getInfoTypeForString("TECH_DUALISMUS"),
				gc.getInfoTypeForString("TECH_RELIGION_CELTIC"),
				gc.getInfoTypeForString("TECH_RELIGION_NORDIC"),
				gc.getInfoTypeForString("TECH_RELIGION_ROME"),
				gc.getInfoTypeForString("TECH_PERSIAN_ROAD")
		]

		# PAE VII: also for Team MP Games
		iTeam = pPlayer.getTeam()
		iRange = gc.getMAX_PLAYERS()
		for i in range(iRange):
			pPlayer = gc.getPlayer(i)
			iOtherTeam = pPlayer.getTeam()
			if iTeam == iOtherTeam:

				if iTechType in lSettlerTechs or (iTechType == gc.getInfoTypeForString("TECH_COLONIZATION2") and pPlayer.getCivilizationType() in lSettlerCivs):
						# Einheit erstellen
						pCapital = pPlayer.getCapitalCity()
						if pCapital is not None and not pCapital.isNone():
								CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_SETTLER"), pCapital.plot(), pPlayer)


def getTechOnConquer(pCity, iPreviousOwner, iNewOwner):
		pPlayer = gc.getPlayer(iNewOwner)
		pPreviousOwner = gc.getPlayer(iPreviousOwner)
		pTeamOld = gc.getTeam(pPreviousOwner.getTeam())
		pTeamNew = gc.getTeam(pPlayer.getTeam())

		bGetTech = False
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ARCHIVE")) or pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_LIBRARY")):
				bGetTech = True
		iRand = CvUtil.myRandom(3, "getTechOnConquer")
		if iRand == 1 or bGetTech:
				bGetTech = False  # falls es keine Tech gibt, dann Forschungsbonus

				TechArray = []
				for i in range(gc.getNumTechInfos()):
						if pTeamOld.isHasTech(i) and not pTeamNew.isHasTech(i):
								if gc.getTechInfo(i) is not None and gc.getTechInfo(i).isTrade():
										TechArray.append(i)
				if TechArray:
						bGetTech = True
						iTechRand = CvUtil.myRandom(len(TechArray), "getTechOnConquer2")
						iTech = TechArray[iTechRand]
						if pPlayer.getCurrentResearch() == iTech:
								pTeamNew.setResearchProgress(iTech, gc.getTechInfo(iTech).getResearchCost()-1, iNewOwner)
						pTeamNew.setHasTech(iTech, 1, iNewOwner, 0, 1)
						if pPlayer.isHuman():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_POPUP_GETTING_TECH", (gc.getTechInfo(iTech).getDescription(), )))
								popupInfo.addPopup(iNewOwner)
						else:
								pPlayer.clearResearchQueue()
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Tech erhalten (Zeile 3465)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Forschungsbonus auf derzeitige Forschung
		if not bGetTech:
				iTechOld = pPreviousOwner.getCurrentResearch()
				iTechNew = pPlayer.getCurrentResearch()

				#iEraPercent = gc.getEraInfo(gc.getTechInfo(iTechNew).getEra()).getResearchPercent()

				# Beim Gewinner: Ein Drittel der Zeit verkuerzen
				# Beim Verlierer: Ein Viertel der Zeit verlaengern
				# Forschungkosten != reale Kosten (+% in Era und Schwierigkeitsgrad)
				if iTechNew != -1:
						iProgress = int(gc.getTechInfo(iTechNew).getResearchCost() / 4) + pCity.getPopulation() * 10
						# Halber Wert bei unterentwickelter CIV
						if pPreviousOwner.getTechScore() < pPlayer.getTechScore():
								iProgress = iProgress / 2

						# No auto-grant, so set to 1 less of full amount => stimmt nicht, weil bei Cost nicht +% von Era und Schw.grad miteinberechnet wird
						# if pTeamNew.getResearchProgress(iTechNew) + iProgress >= gc.getTechInfo(iTechNew).getResearchCost():
						#  iProgress = pTeamNew.getResearchProgress(iTechNew) + iProgress - gc.getTechInfo(iTechNew).getResearchCost() - 1
						pTeamNew.changeResearchProgress(iTechNew, iProgress, iNewOwner)
						if pPlayer.isHuman():
								CyInterface().addMessage(iNewOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_CONQUER_RESEARCH_WINNER", (iProgress,)), None, 2, None, ColorTypes(8), 0, 0, False, False)

				if iTechOld != -1:
						iProgress = int(gc.getTechInfo(iTechOld).getResearchCost() / 4) + pCity.getPopulation() * 10
						iProgress = min(iProgress, pTeamOld.getResearchProgress(iTechOld))
						# Halber Wert bei unterentwickelter CIV
						if pPreviousOwner.getTechScore() < pPlayer.getTechScore():
								iProgress = iProgress / 2
						pTeamOld.changeResearchProgress(iTechOld, -iProgress, iPreviousOwner)
						if pPreviousOwner.isHuman():
								CyInterface().addMessage(iPreviousOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_CONQUER_RESEARCH_LOSER", (iProgress,)), None, 2, None, ColorTypes(7), 0, 0, False, False)


def getGoldkarren(pCity, pPlayer):
		iPop = int(pCity.getPopulation())
		if iPop == 1:
				iBeute = 1
		else:
				iBeute = iPop * 2 - 1
		iBeute = min(10,iBeute) # maximal 10 Goldkarren
		if iBeute > 0:
				for _ in range(iBeute):
						pUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GOLDKARREN"), pCity.plot(), pPlayer)
						pUnit.finishMoves()


def doRefugeeToNeighborCity(pCity, iPreviousOwner, iNewOwner):
		# --- Bevoelkerungszuwachs bei Nachbarstaedten (50% Chance pro Stadt fuer + 1 Pop)
		# --- PAE V Patch4: ab Pop 3 (sonst exploit)
		iX = pCity.getX()
		iY = pCity.getY()
		for x in range(-5, 6):
				for y in range(-5, 6):
						loopPlot = plotXY(iX, iY, x, y)
						if loopPlot is not None and not loopPlot.isNone():
								if loopPlot.isCity():
										loopCity = loopPlot.getPlotCity()
										iLoopOwner = loopCity.getOwner()
										if iLoopOwner != -1 and iLoopOwner != iNewOwner and iLoopOwner != gc.getBARBARIAN_PLAYER():
												iRand = CvUtil.myRandom(2, "doRefugeeToNeighborCity")
												if iRand == 1:
														loopCity.changePopulation(1)
														if gc.getPlayer(iLoopOwner).isHuman():
																CyInterface().addMessage(iLoopOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GETS_POP", (pCity.getName(), loopCity.getName())),
																												 None, 2, "Art/Interface/Buttons/Units/button_emigrant.dds", ColorTypes(13), loopPlot.getX(), loopPlot.getY(), True, True)
														# Kultur & Religion
														if iPreviousOwner != gc.getBARBARIAN_PLAYER():
																# Kultur
																# PAE 7.24 Fluechtlinge bringen fremde Kultur auf das Stadtfeld, Anteil 100 / neue Pop in Prozent
																if iPreviousOwner != iLoopOwner:
																		iOldPop = max(1, loopCity.getPopulation() - 1)
																		iChangeCulture = loopPlot.countTotalCulture() / iOldPop
																		if iChangeCulture > 0:
																				loopPlot.changeCulture(iPreviousOwner, iChangeCulture, True)
																# Religion (ab PAE VII)
																iReligion = getCityReligion(pCity)
																if iReligion != -1:
																	if not loopCity.isHasReligion(iReligion) and PAE_Christen.canSpreadReligion(loopCity, iReligion):
																		loopCity.setHasReligion(iReligion, 1, 1, 0)

														# PAE Provinzcheck
														doCheckCityState(loopCity)
														# ***TEST***
														#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Stadtpop gewachsen durch Krieg (Zeile 3493)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)


def removeSwamp(pCity, sText):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		bFeatSwamp = False
		terrain_swamp = gc.getInfoTypeForString("TERRAIN_SWAMP")
		terrain_grass = gc.getInfoTypeForString("TERRAIN_GRASS")
		iX = pCity.getX()
		iY = pCity.getY()
		for x in range(-1, 2):
				for y in range(-1, 2):
						loopPlot = plotXY(iX, iY, x, y)
						if loopPlot is not None and not loopPlot.isNone():
								if loopPlot.getTerrainType() == terrain_swamp:
										loopPlot.setTerrainType(terrain_grass, 1, 1)
										# 7.21: Modernisierung nur entfernen, wenn sie auf Grasland nicht erlaubt ist
										iImp = loopPlot.getImprovementType()
										if iImp != -1 and not loopPlot.canHaveImprovement(iImp, pPlayer.getTeam(), True):
												loopPlot.setImprovementType(-1)
										bFeatSwamp = True
		if bFeatSwamp and pPlayer.isHuman():
				CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText(sText, (pCity.getName(),)), None, 2, None, ColorTypes(14), iX, iY, False, False)

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Sumpf wird entfernt (Zeile 2232)",1)), None, 2, None, ColorTypes(10), iX, iY, False, False)

# 7.24 Neue Staedte bekommen Gebaeude mit FreeStartEra nach der erreichten Aera des Spielers
# Die DLL vergleicht nur mit der Startaera des Spiels
def doFreeEraBuildings(pCity):
		iPlayer = pCity.getOwner()
		if iPlayer == gc.getBARBARIAN_PLAYER():
				return
		pPlayer = gc.getPlayer(iPlayer)
		iEra = pPlayer.getCurrentEra()
		pCiv = gc.getCivilizationInfo(pPlayer.getCivilizationType())
		for iClass in range(gc.getNumBuildingClassInfos()):
				iBuilding = pCiv.getCivilizationBuildings(iClass)
				if iBuilding == -1:
						continue
				iFreeEra = gc.getBuildingInfo(iBuilding).getFreeStartEra()
				if iFreeEra == -1 or iEra < iFreeEra:
						continue
				if pCity.canConstruct(iBuilding, False, False, True):
						pCity.setNumRealBuilding(iBuilding, 1)


# Bei fortgeschrittenen Spielen soll der Palast in der ersten Stadt autom. erstellt werden
def doCheckCapital(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		if pPlayer.getCurrentEra() > 0:
				pCapital = pPlayer.getCapitalCity()
				if pCapital.isNone():  # or pCapital is None or pCapital == "None":
						# if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_LEADERSHIP")):
						pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_PALACE"), 1)


def doMessageWonderCapture(pCity):
		iOwner = pCity.getOwner()
		if pCity.getNumWorldWonders() > 0:
				for i in range(gc.getNumBuildingInfos()):
						eLoopBuilding = gc.getBuildingInfo(i)
						if pCity.isHasBuilding(i):
								eBuildingClass = gc.getBuildingClassInfo(eLoopBuilding.getBuildingClassType())
								if eBuildingClass.getMaxGlobalInstances() == 1:
										pPlayer = gc.getPlayer(iOwner)
										for iLoopPlayer in range(gc.getMAX_PLAYERS()):
												pLoopPlayer = gc.getPlayer(iLoopPlayer)
												pLoopTeam = gc.getTeam(pLoopPlayer.getTeam())
												if pLoopTeam.isHasMet(pPlayer.getTeam()) and pLoopPlayer.isHuman():
														if iLoopPlayer == iOwner:
																CyInterface().addMessage(iLoopPlayer, False, 10, CyTranslator().getText("TXT_KEY_WONDER_CAPTURE_YOU", (pPlayer.getName(),eLoopBuilding.getDescription())),
																				'', 0, eLoopBuilding.getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
														else:
																CyInterface().addMessage(iLoopPlayer, False, 10, CyTranslator().getText("TXT_KEY_WONDER_CAPTURE", (pPlayer.getName(), eLoopBuilding.getDescription())),
																				'', 0, eLoopBuilding.getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)


def isHasHeldendenkmal(pCity):
		if pCity and not pCity.isNone():
				for iBuilding in L.LHeldendenkmal:
						if pCity.getNumRealBuilding(iBuilding) > 0:
								return True
		return False


def getHeldendenkmalList(pCity):
		lBuildings = []
		for iBuilding in L.LHeldendenkmal:
				if pCity.getNumRealBuilding(iBuilding) > 0:
						lBuildings.append(iBuilding)
		return lBuildings

# rename cities (called from EventManager onCityBuilt)
def doCheckCityName(pCity):
		# init
		Filename = ""
		# Szenarien
		sScenarioName = CvUtil.getScriptData(CyMap().plot(0, 0), ["S", "t"])
		if sScenarioName == "RiseOfGreece":
				Filename = "Cities_RiseOfGreece.txt"
		elif sScenarioName == "BarbaricumRiseOfGreekPoleis":
				Filename = "Cities_BarbaricumRiseOfGreece.txt"
		elif sScenarioName == "EuropeMini":
				Filename = "Cities_Europe_Mini.txt"
		elif sScenarioName == "EuropeLargeCities" and CyMap().getGridWidth() == 90:
				# PAE 7.23: Hellenic ist eine andere Karte als Europe Large
				Filename = "Cities_Europe_Large_Hellenic.txt"
		elif sScenarioName == "EuropeLarge" or sScenarioName == "EuropeLargeCities" or sScenarioName == "SchmelzEuro":
				Filename = "Cities_Europe_Large.txt"
		elif sScenarioName == "CivIIIRiseOfRome":
				Filename = "Cities_CivIIIRiseOfRome.txt"
		# PAE 7.23: weitere Europa- und Eurasia-Karten
		elif sScenarioName == "EuropeSmall" or sScenarioName == "SmalNoddern":
				Filename = "Cities_Europe_Small.txt"
		elif sScenarioName == "Eurasia":
				Filename = "Cities_Eurasia_I.txt"
		elif sScenarioName == "EuropeStandard":
				Filename = "Cities_Europe_Standard.txt"
		elif sScenarioName == "EuropeMedium":
				Filename = "Cities_Europe_Medium.txt"
		elif sScenarioName == "MITTELMEER4000BC":
				# St 17 und M 18 CIVs+Barbs teilen sich die Kennung
				if CyMap().getGridWidth() == 64:
						Filename = "Cities_Europe_Standard.txt"
				elif CyMap().getGridWidth() == 84:
						Filename = "Cities_Europe_Medium.txt"
		elif sScenarioName == "EuropeXL" or sScenarioName == "600BC":
				Filename = "Cities_Europe_XL.txt"
		elif sScenarioName == "EurasiaXL":
				Filename = "Cities_Eurasia_XL.txt"
		elif sScenarioName == "EurasiaXXXLCivs":
				Filename = "Cities_Eurasia_XXXL.txt"
		elif sScenarioName == "" and CyMap().getMapScriptName().lower().find("wbsave") != -1:
				# Eurasia-Karten ohne Kennung im Feld 0,0: nach Kartengroesse
				iW = CyMap().getGridWidth()
				iH = CyMap().getGridHeight()
				if iW == 130 and iH == 70:
						Filename = "Cities_Eurasia_XL.txt"
				elif iW == 169 and iH == 91:
						Filename = "Cities_Eurasia_XXL.txt"
				elif iW == 205 and iH == 120:
						Filename = "Cities_Eurasia_XXXL.txt"

		if Filename != "":
				# init
				# thisCityName = pCity.getName()
				thisCityX = pCity.getX()
				thisCityY = pCity.getY()
				CityNamesFile = open(os.path.join("Mods", PAEMod, "Assets", "XML","Misc",Filename))
				for CurString in CityNamesFile.readlines():
						if "#" in CurString:
								continue
						if "x=" in CurString or "X=" in CurString:
								xRange = getRangeCut(CurString[2:])
						elif "y=" in CurString or "Y=" in CurString:
								yRange = getRangeCut(CurString[2:])
						elif "name=" in CurString or "Name=" in CurString:
								cityName = CurString[5:].strip()

								if "TXT_KEY" in cityName:
										cityName = CyTranslator().getText(cityName, ())

								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("City name: " + cityName,0)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								# for i in xRange:
								#  CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("X",i)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								# for i in yRange:
								#  CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Y",i)), None, 2, None, ColorTypes(10), 0, 0, False, False)

								if thisCityX in xRange and thisCityY in yRange:
										bRename = True
										# check cities
										iNumPlayers = gc.getMAX_PLAYERS()
										for iPlayer in range(iNumPlayers):
												pPlayer = gc.getPlayer(iPlayer)
												for loopCity in CvUtil.getCities(pPlayer):
														if loopCity.getName() == cityName:
																bRename = False
																break  # for iCity
												if not bRename:
														break  # for iPlayer

										# rename city
										if bRename:
												pCity.setName(cityName, 0)
												break  # for CurString
				CityNamesFile.close()


def getRangeCut(string):
		string = str(string)
		string = string.strip()
		if "-" not in string:
				return [int(string)]
		else:
				for i in range(len(string)):
						if string[i] == "-":
								iPos = i
								break
				iBegin = int(string[:iPos])
				iEnd = string[iPos+1:]
				iDiff = int(iEnd) - int(iBegin)
				if iDiff < 0:
						iDiff *= -1
				xyRange = []
				xyRange.append(iBegin)
				for i in range(iDiff):
						iBegin += 1
						xyRange.append(iBegin)
				return xyRange

# PAE Stadtstatus
# 0: Siedlung
# 1: Dorf
# 2: Stadt
# 3: Provinzstadt
# 4: Metropole
def getCityStatus(pCity, iPlayer, iCity, bReturnButton):
		if pCity == None:
				pCity = gc.getPlayer(iPlayer).getCity(iCity)
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_METROPOLE")):
				if bReturnButton:
						return gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_METROPOLE")).getButton()
				else:
						return 4
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZ")):
				if bReturnButton:
						return gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_PROVINZ")).getButton()
				else:
						return 3
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STADT")):
				if bReturnButton:
						return gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_STADT")).getButton()
				else:
						return 2
		elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_KOLONIE")):
				if bReturnButton:
						return gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_KOLONIE")).getButton()
				else:
						return 1

		if bReturnButton:
				return gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_SIEDLUNG")).getButton()
		else:
				return 0

# City Civil War
# Return True: auch wenn Bürgerkrieg gerade im Gang ist oder soeben beendet wird
def doCheckCivilWar(pCity):
		# BTS Bug 10.2023: wo zufällig eine Stadt ohne Namen und falscher ID geschickt wird (im WB wird sie mit Namen und anderer ID angezeigt)
		# getName() check verhindert somit einen python Fehler (c++ exception) auf großen Karten
		if pCity is None or pCity.isNone() or pCity.getName() == "":
				return False
		if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
				return False
		# PAE 7.23: Barbaren haben keinen Buergerkrieg, Rest aus der Zeit vor der Uebernahme entfernen
		if pCity.getOwner() == gc.getBARBARIAN_PLAYER():
				logCivilWar(pCity, 1, "beendet, Grund: Stadt gehoert den Barbaren")
				pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 0)
				return True
		# check General oder Rhetoriker
		if doCityCheckRevoltEnd(pCity):
				return True

		# ***TEST***
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("CIVIL WAR",pCity.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pCity.getName(),pCity.getY())), None, 2, None, ColorTypes(10), 0, 0, False, False)

		# Inits
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		# pPlot = pCity.plot()
		iPop = pCity.getPopulation()
		bHuman = pPlayer.isHuman()

		# alle Einheiten verletzen
		lUnits = doCivilWarHarmUnits(pCity)
		iMilitaryUnits = len(lUnits)

		# in capital, units count double. Maybe check for GovernmentCenter?
		iUnitsExtraCalc = 0
		if pCity.isCapital() or pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
				iUnitsExtraCalc = iMilitaryUnits

		iChance = CvUtil.myRandom(100, "iRandCityCivilWarChances")

		# Chance, dass der Civil War endet: HI 1:20, KI 1:5
		# End of Civil War
		# PAE 7.24 die einzige Stadt eines Volkes beendet den Buergerkrieg sofort
		bOnlyCity = pPlayer.getNumCities() <= 1
		if bOnlyCity or iPop <= iMilitaryUnits + iUnitsExtraCalc or iChance < 5 or not bHuman and iChance < 20:
				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("End Civil War",0)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				if bOnlyCity:
						logCivilWar(pCity, 1, "beendet, Grund: einzige Stadt des Volkes")
				elif iPop <= iMilitaryUnits + iUnitsExtraCalc:
						logCivilWar(pCity, 1, "beendet, Grund: genug Einheiten gegen die Bevoelkerung")
				else:
						logCivilWar(pCity, 1, "beendet, Grund: Zufall")
				pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 0)
				# Der Bürgerkrieg in %s wurde beendet.
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_1", (pCity.getName(),)), "AS2D_WELOVEKING", 2,
										gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
						# popupInfo = CyPopupInfo()
						# popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
						# popupInfo.setText(CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_1", (pCity.getName(),)))
						# popupInfo.addPopup(iPlayer)
				return True

		# In %s tobt immer noch ein Bürgerkrieg! Es steht/stehen x Einheit/en gegen y Bevölkerung!
		if pPlayer.isHuman():
				CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_6", (pCity.getName(), iMilitaryUnits, iPop)), "AS2D_REVOLTSTART",
								2, gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)

		# Chance, dass diese Runde nix passiert: HI 25%, KI 50%
		if iChance < 25 or bHuman and iChance < 50 or iMilitaryUnits < 1:

				iRand = CvUtil.myRandom(iPop + iMilitaryUnits, "iRandCityCivilWarUnitsVsPop")

				# Die Einheiten gewinnen gegen Pop
				if iMilitaryUnits > 0 and iRand > iMilitaryUnits:
						if iPop > 1:
								pCity.changePopulation(-1)
								logCivilWar(pCity, 2, "Einheiten siegen, 1 Einwohner weniger")
						# Es wurden etliche Bürger in %s niedergemetzelt.
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_2", (pCity.getName(),)), None, 2,
												gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Civil War -POP",pCity.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				# es wird eine Einheit gekillt
				elif iMilitaryUnits > 0:

						lHarmedUnits = []
						for loopUnit in lUnits:
								if loopUnit.getDamage() > 74:
										lHarmedUnits.append(loopUnit)

						if lHarmedUnits:

								# kill heavy injured unit
								iRand = CvUtil.myRandom(len(lHarmedUnits), "iRandCityCivilWarUnitLost")

								logCivilWar(pCity, 1, "Mob toetet %s" % gc.getUnitInfo(lHarmedUnits[iRand].getUnitType()).getType())
								lHarmedUnits[iRand].kill(True, -1)
								iMilitaryUnits -= 1

								# Negative Zufriedenheit auf Grund anderer Bedingungen etwas zurücksetzen
								iHappiness = pCity.getExtraHappiness()
								if iHappiness < 0:
									pCity.changeExtraHappiness(1)

								# Der Mob in %s konnte eine Einheit töten.
								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_3", (pCity.getName(),)), None, 2,
														gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										popupInfo.setText(CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_3", (pCity.getName(),)))
										popupInfo.addPopup(iPlayer)
								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Civil War -UNIT",pCity.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Stadt wird barbarisch, wenn keine Einheiten mehr drin sind
				if iMilitaryUnits <= 0:
						logCivilWar(pCity, 1, "Stadt geht an die Barbaren, Grund: keine Einheiten mehr in der Stadt")
						pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 0)

						# Negative Zufriedenheit auf Grund voriger Features komplett zurücksetzen
						iHappiness = pCity.getExtraHappiness()
						if iHappiness < 0:
							pCity.changeExtraHappiness(iHappiness*(-1))

						# Ihr habt die Stadt %s verloren.
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_4", (pCity.getName(),)), "AS2D_REVOLTSTART", 2,
												gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_4", (pCity.getName(),)))
								popupInfo.addPopup(iPlayer)

						# PAE 7.24 Feldkultur merken, die DLL loescht sie bei bTrade im 3x3 um die Stadt
						iX = pCity.getX()
						iY = pCity.getY()
						lPlotCulture = []
						for iDX in range(-1, 2):
								for iDY in range(-1, 2):
										pLoopPlot = plotXY(iX, iY, iDX, iDY)
										if pLoopPlot is not None and not pLoopPlot.isNone():
												lPlotCulture.append((pLoopPlot, pLoopPlot.getCulture(iPlayer)))

						#doRenegadeCity(pCity, gc.getBARBARIAN_PLAYER(), None)
						# pPlayer.acquireCity (CyCity pCity, BOOL bConquest, BOOL bTrade)
						gc.getPlayer(gc.getBARBARIAN_PLAYER()).acquireCity(pCity, False, True)

						# PAE 7.24 Feldkultur zuruecksetzen, sonst zaehlt sie nach der Rueckeroberung als fremd
						for pLoopPlot, iCulture in lPlotCulture:
								if iCulture > 0:
										pLoopPlot.setCulture(iPlayer, iCulture, True)

						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("BarbarCity",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
		return True

def doStartCivilWar(pCity, iChance, szReason):
		if pCity is None or pCity.isNone():
				return
		# PAE 7.23: nicht bei Barbaren, die Stadt ginge von Barbaren an Barbaren
		if pCity.getOwner() == gc.getBARBARIAN_PLAYER():
				return
		# PAE 7.24 nicht in der einzigen Stadt eines Volkes, auch nicht durch Aufstand, Religion oder Tod des Generals
		if gc.getPlayer(pCity.getOwner()).getNumCities() <= 1:
				logCivilWar(pCity, 2, "kein Ausbruch, Grund: einzige Stadt des Volkes, Ausloeser %s" % szReason)
				return

		if CvUtil.myRandom(100, "iRandStartCityCivilWar") < iChance:
				iPlayer = pCity.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Start Civil War",pCity.getPopulation())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				# PAE 7.23 KI-Log
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
						logCivilWar(pCity, 1, "flammt neu auf, Grund: %s" % szReason)
				else:
						logCivilWar(pCity, 1, "bricht aus, Grund: %s" % szReason)
				pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 1)
				# Ein Bürgerkrieg ist in %s1 ausgebrochen!
				if pPlayer.isHuman():
						CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_5", (pCity.getName(),)), "AS2D_REVOLTSTART", 2,
										gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
						# PAE 7.23: Popup mit Erklaerung, Kurzmeldung bleibt _5
						popupInfo.setText(CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_7", (pCity.getName(),)))
						popupInfo.addPopup(iPlayer)

				# Es gibt Städte, die haben Units > Pop. Das wäre sonst ohne Auswirkung.
				# A: Einheiten verletzen
				# B: 50:50 Pop -1
				doCivilWarHarmUnits(pCity)
				
				# PAE 7.1: Stadtmauerverteidigung halbieren
				# PAE 7.21: verbleibende Verteidigung halbieren, vorher wurde repariert
				iDefense = gc.getMAX_CITY_DEFENSE_DAMAGE() - pCity.getDefenseDamage()
				iDamage = iDefense / 2
				pCity.changeDefenseDamage(iDamage)

				# Die Einheiten gewinnen gegen Pop
				if CvUtil.myRandom(2, "iRandCityCivilWarPop-1") == 1:
						if pCity.getPopulation() > 1:
								pCity.changePopulation(-1)
						# Es wurden etliche Bürger in %s niedergemetzelt.
						if pPlayer.isHuman():
								CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_CIVIL_WAR_2", (pCity.getName(),)), None, 2,
												gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")).getButton(), ColorTypes(7), pCity.getX(), pCity.getY(), True, True)
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Civil War -POP",pCity.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)


def doCivilWarHarmUnits(pCity):
		if pCity is None or pCity.isNone():
				return
		iPlayer = pCity.getOwner()
		pPlot = pCity.plot()
		lUnits = []
		# Einheiten verletzen
		for i in range(pPlot.getNumUnits()):
				pUnit = pPlot.getUnit(i)
				if pUnit.getOwner() == iPlayer and pUnit.isMilitaryHappiness():
						lUnits.append(pUnit)

						iPrevDamage = pUnit.getDamage()
						if iPrevDamage >= 90:
								continue

						iDamage = 20 + CvUtil.myRandom(20, "iRandCityCivilWarUnitDamage")
						if iPrevDamage + iDamage >= 90:
								pUnit.setDamage(90, iPlayer)
						else:
								pUnit.changeDamage(iDamage, False)

		return lUnits

# Project : Panhellenion
# Alle Städte bekommen den Hellenismus Kult (inkl. Vasallen)
def doPanhellenismus(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		iCorp = gc.getInfoTypeForString("CORPORATION_7")
		for pCity in CvUtil.getCities(pPlayer):
				if pCity and not pCity.isNone():
						if not pCity.isHasCorporation(iCorp):
								pCity.setHasCorporation(iCorp, 1, 0, 1)

		iHegemonTeam = pPlayer.getTeam()
		# pHegemonTeam = gc.getTeam(iHegemonTeam)
		for ii in range(gc.getMAX_PLAYERS()):
				pLoopPlayer = gc.getPlayer(ii)
				if pLoopPlayer.isAlive():
						iTeam = pLoopPlayer.getTeam()
						pTeam = gc.getTeam(iTeam)
						if pTeam.isVassal(iHegemonTeam):
								for pCity in CvUtil.getCities(pLoopPlayer):
										if pCity and not pCity.isNone():
												if not pCity.isHasCorporation(iCorp):
														pCity.setHasCorporation(iCorp, 1, 0, 0)

# Reliquie wird erzeugt
def getHolyRelic(pCity, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_MARTYRIUM")):
				iBuilding = gc.getInfoTypeForString("BUILDING_MARTYRION")
				iReligion = gc.getInfoTypeForString("RELIGION_CHRISTIANITY")
				if pPlayer.getStateReligion() == iReligion and pCity.isHasReligion(iReligion):

						bRelic = False
						if pCity.isHasBuilding(iBuilding):
								pCity.setNumRealBuilding(iBuilding, 0)
								bRelic = True
						elif CvUtil.myRandom(10, "iRandCityRelic") == 1:
								bRelic = True

						if bRelic:
								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_INFO_RELIC", (pCity.getName(),)), None, 2,
														gc.getUnitInfo(gc.getInfoTypeForString("UNIT_RELIC")).getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)
								NewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_RELIC"), pCity.plot(), pPlayer)
								NewUnit.finishMoves()

# onCityRazed: Missionar erstellen
def getCityMissionar(pCity, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		iReligion = pPlayer.getStateReligion()
		if iReligion > -1 and pCity.isHasReligion(iReligion):
				for iUnit in range(gc.getNumUnitInfos()):
						if gc.getUnitInfo(iUnit).getPrereqReligion() == iReligion and "MISSIONARY" in gc.getUnitInfo(iUnit).getTextKey():
								CvUtil.spawnUnit(iUnit, pCity.plot(), pPlayer)
								break


def isCityState(iPlayer):
		# city states / Stadtstaaten
		return gc.getTeam(gc.getPlayer(iPlayer).getTeam()).isHasTech(gc.getInfoTypeForString("TECH_CITY_STATE"))

# in EventManager
# onCityAcquired(pCity, True)
# onCityDoTurn(pCity, False)
def doCheckDyingGeneral(pCity, bOnCityAcquired):
		eBuildingStadt = gc.getInfoTypeForString("BUILDING_STADT")
		if pCity.isHasBuilding(eBuildingStadt):
				eBuildingClass = gc.getBuildingInfo(eBuildingStadt).getBuildingClassType()
				if bOnCityAcquired:
						pCity.setBuildingHappyChange(eBuildingClass, 0)
						return
				iHappy = pCity.getBuildingHappyChange(eBuildingClass)
				if iHappy != 0:
						if CvUtil.myRandom(20, "iRandCityRelic") == 1:
								if iHappy < 0: iHappy += 1
								else: iHappy -= 1
								pCity.setBuildingHappyChange(eBuildingClass, iHappy)

def getTaxesLimit(pPlayer):
		if (pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_DEMOCRACY")) or
				pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_ARISTOKRATIE")) or
				pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_IMPERATOR"))
		):
				return 50
		else:
				return 75

def getCityReligion(pCity):
		iPlayer = pCity.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iPlayerReligion = -1 # keine Religion
		lReligions = []
		iStateReligion = pPlayer.getStateReligion()
		iRange = gc.getNumReligionInfos()
		for iRel in range(iRange):
			if pCity.isHasReligion(iRel):
				if iRel == iStateReligion:
					iPlayerReligion = iRel
					break
				lReligions.append(iRel)

		if iPlayerReligion == -1:
			if len(lReligions):
				iRand = CvUtil.myRandom(len(lReligions), "setUnitReligion")
				iPlayerReligion = lReligions[iRand]
			# Das nicht, sonst haben die Auswanderer eroberter (barbarischer) Städte automatisch die Staatsreligion des Eroberers
			#else:
			#	iPlayerReligion = iStateReligion
		return iPlayerReligion

# PAE 7.15: Piratennester heilen Piraten in einer Runde (auch von fremden Nationen)
def doHealPirates(pCity):
		if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PIRATENNEST")):
			return

		pPlot = pCity.plot()
		iNumUnits = pPlot.getNumUnits()
		if iNumUnits > 0:
			for k in range(iNumUnits):
				pLoopUnit = pPlot.getUnit(k)
				if pLoopUnit.getUnitType() in L.LFormationNoNaval and pLoopUnit.getUnitType() != gc.getInfoTypeForString("UNIT_WORKBOAT"):
					iDamage = pLoopUnit.getDamage()
					if iDamage > 0:
						pLoopUnit.setDamage(0, -1)
						if gc.getPlayer(pLoopUnit.getOwner()).isHuman():
							CyInterface().addMessage(pLoopUnit.getOwner(), True, 15, CyTranslator().getText("TXT_KEY_INFO_HEAL_PIRATE", (pCity.getName(), 0)),
										"AS2D_BUILD_DRYDOCK", 2, "Art/Interface/Buttons/Actions/button_action_merc_elite.dds", ColorTypes(11), pCity.getX(), pCity.getY(), True, True)


