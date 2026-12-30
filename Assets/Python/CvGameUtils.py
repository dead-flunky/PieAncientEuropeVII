# Sid Meier's Civilization 4
# Copyright Firaxis Games 2005
# Edited by pierre@voak.at (pie), Austria
# Implementation of miscellaneous game functions
# Some functions are only available when changed in Assets/PythonCallbackDefines.xml  (but not all!)

import CvUtil
from CvPythonExtensions import (CyGlobalContext, PlotStyles, OrderTypes,
								PlotLandscapeLayers, CyTranslator, plotXY,
								DomainTypes, ColorTypes, CyMap,
								UnitAITypes, CommandTypes, CyInterface,
								DirectionTypes, CyCity, FontSymbols,
								CyGame, CyEngine, MissionTypes, YieldTypes,
								TechTypes, CommerceTypes, BuildingTypes,
								CyGameTextMgr, WidgetTypes,
								TradeData, TradeableItems, DenialTypes,
								UnitTypes, isLimitedWonderClass,
								plotDirection, MissionAITypes, plotDistance)
# import CvEventInterface
# import Popup as PyPopup
import PyHelpers
#import CvRiverUtil
import PAE_Trade
import PAE_Cultivation
import PAE_City
import PAE_Unit
import PAE_Sklaven
import PAE_Disasters
import PAE_Barbaren
import PAE_Mercenaries
import PAE_Lists as L

# TODO remove
# DEBUG code for Python 3 linter
# unicode = str
# xrange = range

# globals
gc = CyGlobalContext()
localText = CyTranslator()
PyPlayer = PyHelpers.PyPlayer
PyInfo = PyHelpers.PyInfo
PyCity = PyHelpers.PyCity
PyGame = PyHelpers.PyGame


class CvGameUtils:
		"Miscellaneous game functions"

		def __init__(self):
				# PAE Veterans to Reservists feature
				# self.lUnitsNoAIReservists => PAE_Lists.LUnitsNoAIReservists
				# self.lUnitAuxiliar => PAE_Lists.LUnitAuxiliar

				# PAE - vars for AI feature checks (for better turn times)
				self.PAE_AI_ID = -1
				self.PAE_AI_Slaves_Owner = -1
				self.PAE_AI_Cities_Slaves = []
				self.PAE_AI_Cities_Slavemarket = []

		# Wird am Ende einer Runde ausgefuehrt
		def isVictoryTest(self):

				# --- PAE: Automated trade routes (Boggy, Flunky, Pie)
				# --- PAE: AI Generals with Rhetorik adds morale to all units they move through
				iRange = gc.getMAX_PLAYERS()
				for i in range(iRange):
						pPlayer = gc.getPlayer(i)
						# if pPlayer.isHuman():
						(pLoopUnit, pIter) = pPlayer.firstUnit(False)
						while pLoopUnit:
								if pLoopUnit.getUnitType() in L.LTradeUnits:
										PAE_Trade.doAutomateMerchant(pLoopUnit)
								elif pLoopUnit.getLeaderUnitType() > -1 and not pPlayer.isHuman():
										if pLoopUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RHETORIK")):
												PAE_Unit.doMoralUnitsAI(pLoopUnit)
								(pLoopUnit, pIter) = pPlayer.nextUnit(pIter, False)

				# --- BTS ---
				return gc.getGame().getElapsedGameTurns() > 10

		def isVictory(self, argsList):
				# eVictory = argsList[0]
				return True

		def isPlayerResearch(self, argsList):
				# ePlayer = argsList[0]
				return True

		def getExtraCost(self, argsList):
				# ePlayer = argsList[0]
				return 0

		def createBarbarianCities(self):
				return False

		def createBarbarianUnits(self):
				return False

		def skipResearchPopup(self, argsList):
				# ePlayer = argsList[0]
				return False

		def showTechChooserButton(self, argsList):
				# ePlayer = argsList[0]
				return True

		def getFirstRecommendedTech(self, argsList):
				# ePlayer = argsList[0]
				return TechTypes.NO_TECH

		def getSecondRecommendedTech(self, argsList):
				# ePlayer = argsList[0]
				# eFirstTech = argsList[1]
				return TechTypes.NO_TECH

		def canRazeCity(self, argsList):
				# iRazingPlayer, pCity = argsList
				return True

		def canDeclareWar(self, argsList):
				# iAttackingTeam, iDefendingTeam = argsList
				return True

		def skipProductionPopup(self, argsList):
				# pCity = argsList[0]
				return False

		def showExamineCityButton(self, argsList):
				# pCity = argsList[0]
				return True

		def getRecommendedUnit(self, argsList):
				# pCity = argsList[0]
				return UnitTypes.NO_UNIT

		def getRecommendedBuilding(self, argsList):
				pCity = argsList[0]
				# PAE: In Staedten den Taubenschlag empfehlen
				eBuilding = gc.getInfoTypeForString("BUILDING_TAUBENSCHLAG")
				if pCity.canConstruct(eBuilding, False, False, False):
						return eBuilding
				return BuildingTypes.NO_BUILDING

		def updateColoredPlots(self):
				pHeadSelectedUnit = CyInterface().getHeadSelectedUnit()
				if pHeadSelectedUnit is not None and not pHeadSelectedUnit.isNone():
						# if pHeadSelectedUnit.plot().getOwner() == pHeadSelectedUnit.getOwner():
						iUnitType = pHeadSelectedUnit.getUnitType()
						iPlayer = pHeadSelectedUnit.getOwner()
						pPlayer = gc.getPlayer(iPlayer)
						iTeam = pPlayer.getTeam()
						pTeam = gc.getTeam(iTeam)
						
						# PAE VII: Vasall und Team Mitglieder
						lTeamPlayer = []
						iRange = gc.getMAX_PLAYERS()
						for i in range(iRange):
							pTmp = gc.getPlayer(i)
							iTmp = pTmp.getTeam()
							if iTmp == iTeam or gc.getTeam(iTmp).isVassal(iTeam):
								lTeamPlayer.append(i)

						if not CyInterface().isCityScreenUp():

								# Gebildeter Sklave
								if iUnitType == gc.getInfoTypeForString("UNIT_SLAVE_EDUCATED"):
									iMapW = gc.getMap().getGridWidth()
									iMapH = gc.getMap().getGridHeight()
									iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
									for x in range(iMapW):
										for y in range(iMapH):
											loopPlot = gc.getMap().plot(x, y)
											if loopPlot is not None and not loopPlot.isNone():
												if loopPlot.getFeatureType() == iDarkIce:
													continue
												if loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
													continue
												if loopPlot.getOwner() == iPlayer:
													# Latifundium oder Village/Dorf
													iImprovement = loopPlot.getImprovementType()
													if (iImprovement != -1 and iImprovement in L.LVillages):
														CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_TECH_GREEN", 1)

									# Schulen und Bibliotheken
									if pTeam.isHasTech(gc.getInfoTypeForString("TECH_GRAMMATIK")):
											iBuildingStadt = gc.getInfoTypeForString("BUILDING_STADT")
											iSchule = gc.getInfoTypeForString("BUILDING_SCHULE")
											iLibrary = gc.getInfoTypeForString("BUILDING_LIBRARY")
											# PAE 7.24 Palastbibliothek
											iPalaceLibrary = gc.getInfoTypeForString("BUILDING_LIBRARY3")
											iPalaceLibraryClass = gc.getBuildingInfo(iPalaceLibrary).getBuildingClassType()
											# Settled Slaves and Glads
											eSpecialistGlad = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
											eSpecialistHouse = gc.getInfoTypeForString("SPECIALIST_SLAVE")
											eSpecialistFood = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
											eSpecialistProd = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")
											eSpecialistEdu = gc.getInfoTypeForString("SPECIALIST_SLAVE_EDUCATED")
											for i in lTeamPlayer:
												loopPlayer = gc.getPlayer(i)
												(loopCity, pIter) = loopPlayer.firstCity(False)
												while loopCity:
													if not loopCity.isNone():
														iCityGlads = loopCity.getFreeSpecialistCount(eSpecialistGlad)
														iCitySlavesHaus = loopCity.getFreeSpecialistCount(eSpecialistHouse)
														iCitySlavesFood = loopCity.getFreeSpecialistCount(eSpecialistFood)
														iCitySlavesProd = loopCity.getFreeSpecialistCount(eSpecialistProd)
														iCitySlavesEdu = loopCity.getFreeSpecialistCount(eSpecialistEdu)
														iSlaves = iCityGlads + iCitySlavesHaus + iCitySlavesFood + iCitySlavesProd + iCitySlavesEdu
														if iSlaves < loopCity.getPopulation(): bOK = True
														else: bOK = False

														# Schule / School
														if loopCity.isHasBuilding(iBuildingStadt):
															if not loopCity.isHasBuilding(iSchule):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
																bOK = False

														# Anzahl Sklaven
														if bOK:
															CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

														# Bibliothek / Library
														elif loopCity.isHasBuilding(iLibrary):
															iCulture = loopCity.getBuildingCommerceByBuilding(CommerceTypes.COMMERCE_RESEARCH, iLibrary)
															if iCulture < 10:
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

														# PAE 7.24 Palastbibliothek / Palace Library
														if not bOK and loopCity.isHasBuilding(iPalaceLibrary):
															if loopCity.getBuildingCommerceChange(iPalaceLibraryClass, CommerceTypes.COMMERCE_RESEARCH) < PAE_Sklaven.iMaxPalaceLibraryResearch:
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

													(loopCity, pIter) = loopPlayer.nextCity(pIter, False)

								# Worker, Arbeitstrupp oder Sklave, Slave
								elif (iUnitType == gc.getInfoTypeForString("UNIT_WORKER") or iUnitType == gc.getInfoTypeForString("UNIT_SLAVE") or iUnitType == gc.getInfoTypeForString("UNIT_WORK_ELEPHANT")):
										if iUnitType == gc.getInfoTypeForString("UNIT_SLAVE"):
												bSlave = True
										else:
												bSlave = False
										iMapW = gc.getMap().getGridWidth()
										iMapH = gc.getMap().getGridHeight()
										iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
										iOreCamp = gc.getInfoTypeForString("IMPROVEMENT_ORE_CAMP")
										iCamp = gc.getInfoTypeForString("IMPROVEMENT_CAMP")
										lCampBonus = [
												gc.getInfoTypeForString("BONUS_DEER"),
												gc.getInfoTypeForString("BONUS_FUR"),
												gc.getInfoTypeForString("BONUS_LION"),
												gc.getInfoTypeForString("BONUS_CAMEL"),
												gc.getInfoTypeForString("BONUS_HUNDE"),
												gc.getInfoTypeForString("BONUS_WALRUS"),
												gc.getInfoTypeForString("BONUS_IVORY"),
												gc.getInfoTypeForString("BONUS_IVORY2")
										]
										# 7.19.2 Bauauftraege fuer Modernisierungen und Strassen
										lImpBuilds = []
										lRouteBuilds = []
										for iBuild in range(gc.getNumBuildInfos()):
												if gc.getBuildInfo(iBuild).getImprovement() != -1:
														lImpBuilds.append(iBuild)
												elif gc.getBuildInfo(iBuild).getRoute() != -1:
														lRouteBuilds.append(iBuild)
										for x in range(iMapW):
												for y in range(iMapH):
														loopPlot = gc.getMap().plot(x, y)
														if loopPlot is not None and not loopPlot.isNone():
																if loopPlot.getFeatureType() == iDarkIce:
																		continue
																if loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
																		continue
																if loopPlot.getOwner() == iPlayer:
																		eBonus = loopPlot.getBonusType(iPlayer)
																		if eBonus != -1:
																				iImprovement = loopPlot.getImprovementType()
																				# 7.19.2 nur markieren wenn die Einheit hier jetzt etwas Passendes bauen kann
																				if iImprovement == -1 or not gc.getImprovementInfo(iImprovement).isImprovementBonusTrade(eBonus) and not gc.getImprovementInfo(iImprovement).isActsAsCity():
																						for iBuild in lImpBuilds:
																								if gc.getImprovementInfo(gc.getBuildInfo(iBuild).getImprovement()).isImprovementBonusTrade(eBonus) and pHeadSelectedUnit.canBuild(loopPlot, iBuild, False):
																										CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
																										break
																				elif not loopPlot.isBonusNetwork(iTeam):
																						# 7.19.2 fehlende Strasse
																						for iBuild in lRouteBuilds:
																								if pHeadSelectedUnit.canBuild(loopPlot, iBuild, False):
																										CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
																										break
																				elif iImprovement == iCamp and eBonus not in lCampBonus:
																						if loopPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_FOREST"):
																								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG")):
																										CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
																						elif loopPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_DICHTERWALD"):
																								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG2")):
																										CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
																				elif iImprovement == iOreCamp:
																						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MINING")):
																								CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
																		# Latifundium oder Village/Dorf
																		if bSlave:
																				iImprovement = loopPlot.getImprovementType()
																				if iImprovement != -1 and (iImprovement in L.LLatifundien or iImprovement in L.LVillages):
																						CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_TECH_GREEN", 1)

										# Sklavenmarkt
										if bSlave:
											iBuildingStadt = gc.getInfoTypeForString("BUILDING_KOLONIE") # (Dorf, vormals BUILDING_STADT)
											iSklavenmarkt = gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")
											# Settled Slaves and Glads
											eSpecialistGlad = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
											eSpecialistHouse = gc.getInfoTypeForString("SPECIALIST_SLAVE")
											eSpecialistFood = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
											eSpecialistProd = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")
											eSpecialistEdu = gc.getInfoTypeForString("SPECIALIST_SLAVE_EDUCATED")
											for i in lTeamPlayer:
												loopPlayer = gc.getPlayer(i)
												(loopCity, pIter) = loopPlayer.firstCity(False)
												while loopCity:
													if not loopCity.isNone():
														iCityGlads = loopCity.getFreeSpecialistCount(eSpecialistGlad)
														iCitySlavesHaus = loopCity.getFreeSpecialistCount(eSpecialistHouse)
														iCitySlavesFood = loopCity.getFreeSpecialistCount(eSpecialistFood)
														iCitySlavesProd = loopCity.getFreeSpecialistCount(eSpecialistProd)
														iCitySlavesEdu = loopCity.getFreeSpecialistCount(eSpecialistEdu)
														iSlaves = iCityGlads + iCitySlavesHaus + iCitySlavesFood + iCitySlavesProd + iCitySlavesEdu
														if iSlaves < loopCity.getPopulation(): bOK = True
														else: bOK = False
														if loopCity.isHasBuilding(iBuildingStadt):
															if not loopCity.isHasBuilding(iSklavenmarkt):
																if gc.getTeam(loopPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_SKLAVENMARKT")):
																	CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
																	bOK = False
														if bOK:
															CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

													(loopCity, pIter) = loopPlayer.nextCity(pIter, False)

								# Hunter
								if iUnitType == gc.getInfoTypeForString("UNIT_HUNTER"):
										loopPlot = PAE_Unit.huntingCity(pHeadSelectedUnit)
										if loopPlot:
												CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

										# Cities im Jagdradius
										#(loopCity, pIter) = pPlayer.firstCity(False)
										#while loopCity:
										#		loopPlot = loopCity.plot()
										#		if PAE_Unit.huntingDistance(loopPlot, pHeadSelectedUnit.plot()):
										#				CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
										#		else:
										#				CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_RED", 1)
										#		(loopCity, pIter) = pPlayer.nextCity(pIter, False)

										# Wälder ohne Lager (nur bei Deer und Fur)
										#iMapW = gc.getMap().getGridWidth()
										#iMapH = gc.getMap().getGridHeight()
										#iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
										#iCamp = gc.getInfoTypeForString("IMPROVEMENT_CAMP")
										#lBonus = [
										#		gc.getInfoTypeForString("BONUS_DEER"),
										#		gc.getInfoTypeForString("BONUS_FUR")
										#]
										#for x in range(iMapW):
										#		for y in range(iMapH):
										#				loopPlot = gc.getMap().plot(x, y)
										#				if loopPlot is not None and not loopPlot.isNone():
										#						if loopPlot.getFeatureType() == iDarkIce:
										#								continue
										#						if loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
										#								continue
										#						#if loopPlot.getFeatureType() in L.LForests:
										#						if loopPlot.getOwner() == iPlayer:
										#								if loopPlot.getBonusType(iPlayer) in lBonus:
										#										eBonus = loopPlot.getBonusType(iPlayer)
										#										eImprovement = loopPlot.getImprovementType()
										#										if eImprovement == -1 or not gc.getImprovementInfo(eImprovement).isImprovementBonusTrade(eBonus):
										#												CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)
										#								elif loopPlot.getFeatureType() in L.LForests:
										#										if loopPlot.getImprovementType() == -1:
										#												CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_DARK_GREEN", 1)


								# Auswanderer
								elif iUnitType == gc.getInfoTypeForString("UNIT_EMIGRANT"):
										iMapW = gc.getMap().getGridWidth()
										iMapH = gc.getMap().getGridHeight()
										iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
										iCottage = gc.getInfoTypeForString("IMPROVEMENT_COTTAGE")
										iTeam = pPlayer.getTeam()
										for x in range(iMapW):
												for y in range(iMapH):
														loopPlot = gc.getMap().plot(x, y)
														if loopPlot is not None and not loopPlot.isNone():
																if loopPlot.getFeatureType() == iDarkIce or loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
																		continue
																if loopPlot.getOwner() == iPlayer:
																		if loopPlot.isPlayerCityRadius(iPlayer):
																				# Village/Dorf
																				iImprovement = loopPlot.getImprovementType()
																				if iImprovement in L.LVillages or (iImprovement == -1 and loopPlot.canHaveImprovement(iCottage, iTeam, False)):
																						CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_TECH_GREEN", 1)
																				elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_VILLAGE") and pTeam.isHasTech(gc.getInfoTypeForString("TECH_HEILKUNDE")):
																						CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_TECH_GREEN", 1)


								# Cultivation
								elif iUnitType in L.LCultivationUnits + L.LTradeUnits:

										# Workboat, Arbeitsboot
										if iUnitType == gc.getInfoTypeForString("UNIT_WORKBOAT"):
												iMapW = gc.getMap().getGridWidth()
												iMapH = gc.getMap().getGridHeight()
												iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
												for x in range(iMapW):
														for y in range(iMapH):
																loopPlot = gc.getMap().plot(x, y)
																if loopPlot is not None and not loopPlot.isNone():
																		if loopPlot.getFeatureType() == iDarkIce:
																				continue
																		if not loopPlot.isWater():
																				continue
																		if loopPlot.getOwner() in lTeamPlayer:
																				eBonus = loopPlot.getBonusType(loopPlot.getOwner())
																				if eBonus != -1:
																						iImprovement = loopPlot.getImprovementType()
																						if iImprovement == -1:
																								CyEngine().addColoredPlotAlt(loopPlot.getX(), loopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)

										# 7.19.2: Handelskarren / Karawane an Land: immer weisse Kreise auf aufgedeckten herrenlosen Ressourcen (moegliche Handelsposten).
										# Stand vorher in einem eigenen elif weiter unten, das wegen dieses Zweigs nie erreicht wurde.
										if iUnitType in L.LTradeUnits and pHeadSelectedUnit.getDomainType() == DomainTypes.DOMAIN_LAND:
												iMapW = gc.getMap().getGridWidth()
												iMapH = gc.getMap().getGridHeight()
												iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
												for x in range(iMapW):
														for y in range(iMapH):
																loopPlot = gc.getMap().plot(x, y)
																if loopPlot is None or loopPlot.isNone():
																		continue
																if loopPlot.getFeatureType() == iDarkIce:
																		continue
																if loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
																		continue
																if loopPlot.getOwner() != -1 or not loopPlot.isRevealed(iTeam, False):
																		continue
																if loopPlot.getBonusType(iTeam) != -1:
																		CyEngine().addColoredPlotAlt(x, y, PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)

										eBonus = CvUtil.getScriptData(pHeadSelectedUnit, ["b"], -1)
										if eBonus != -1:  # and not gc.getActivePlayer().isOption(PlayerOptionTypes.PLAYEROPTION_NO_UNIT_RECOMMENDATIONS):
											if eBonus in L.LBonusStratCultivatable:
												self.colorPlots4strategicBonus(pHeadSelectedUnit, eBonus)
											# PAE 7.23 Handelsware ohne Kreise, nur kultivierbare Gueter
											elif eBonus in L.LBonusCultivatable or eBonus in L.LBonusCultivatableCoast:
												(loopCity, pIter) = pPlayer.firstCity(False)
												while loopCity:
													#loopCity = pHeadSelectedUnit.plot().getWorkingCity()
													if not loopCity.isNone() and loopCity.getOwner() == iPlayer:
														bShip = pHeadSelectedUnit.getDomainType() == DomainTypes.DOMAIN_SEA
														lGreenPlots = []
														# PAE 7.24 Gruen nur auf Feldern ohne Ressource, sonst ueberdeckte Gruen das Orange bzw Rot
														for iI in range(gc.getNUM_CITY_PLOTS()):
															pLoopPlot = loopCity.getCityIndexPlot(iI)
															if pLoopPlot is None or pLoopPlot.isNone():
																continue
															if bShip and not pLoopPlot.isWater():
																continue
															ePlotBonus = pLoopPlot.getBonusType(iTeam)
															bChance = PAE_Cultivation._isBonusCultivationChance(iPlayer, pLoopPlot, eBonus, False, loopCity)
															if ePlotBonus == -1:
																if bChance:
																	lGreenPlots.append(pLoopPlot)
															elif bChance or eBonus not in L.LBonusPlantation and ePlotBonus in L.LBonusCultivatable:
																if ePlotBonus in L.LBonusCorn and eBonus in L.LBonusCorn or ePlotBonus in L.LBonusLivestock and eBonus in L.LBonusLivestock:
																	CyEngine().addColoredPlotAlt(pLoopPlot.getX(), pLoopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_YIELD_FOOD", 1)
																else:
																	CyEngine().addColoredPlotAlt(pLoopPlot.getX(), pLoopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_PALE_RED", 1)
														# PAE 7.22: Stadtfeld nur wenn einziger moeglicher Plot
														for pLoopPlot in lGreenPlots:
															if pLoopPlot.isCity() and len(lGreenPlots) > 1:
																continue
															CyEngine().addColoredPlotAlt(pLoopPlot.getX(), pLoopPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_TECH_GREEN", 1)
														#pBestPlot = PAE_Cultivation.AI_bestCultivation(loopCity, 0, eBonus)
														# if pBestPlot:
														#    CyEngine().addColoredPlotAlt(pBestPlot.getX(), pBestPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1.0)
														#    pSecondBestPlot = PAE_Cultivation.AI_bestCultivation(loopCity, 1, eBonus)
														#    if pSecondBestPlot:
														#        CyEngine().addColoredPlotAlt(pSecondBestPlot.getX(), pSecondBestPlot.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1.0)
													(loopCity, pIter) = pPlayer.nextCity(pIter, False)

										# PAE 7.24 leeres Fuhrwerk: blau = Gut von hier passt dort, weiss = freier Platz fuer Getreide oder Vieh
										elif iUnitType == gc.getInfoTypeForString("UNIT_SUPPLY_FOOD"):
											lLocalGoods = []
											if pHeadSelectedUnit.plot().isCity():
												lLocalGoods = PAE_Cultivation._getCollectableGoods4Cultivation(pHeadSelectedUnit.plot().getPlotCity(), pHeadSelectedUnit)
											(loopCity, pIter) = pPlayer.firstCity(False)
											while loopCity:
												if not loopCity.isNone():
													bBlue = False
													for eLocalBonus in lLocalGoods:
														if PAE_Cultivation._bonusIsCultivatableFromCity(iPlayer, loopCity, eLocalBonus, False):
															bBlue = True
															break
													if bBlue:
														CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_CYAN", 1)
													elif PAE_Cultivation._isCityCultivationPossible(loopCity, 0):
														CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Donkey/Esel
								elif iUnitType == gc.getInfoTypeForString("UNIT_ESEL"):
										eBonus = gc.getInfoTypeForString("BONUS_ESEL")
										self.colorPlots4strategicBonus(pHeadSelectedUnit, eBonus)

								# Horse/Pferd
								elif iUnitType == gc.getInfoTypeForString("UNIT_HORSE"):
										eBonus = gc.getInfoTypeForString("BONUS_HORSE")
										self.colorPlots4strategicBonus(pHeadSelectedUnit, eBonus)

								# Camel/Kamel
								elif iUnitType == gc.getInfoTypeForString("UNIT_CAMEL"):
										eBonus = gc.getInfoTypeForString("BONUS_CAMEL")
										self.colorPlots4strategicBonus(pHeadSelectedUnit, eBonus)

								# Elephant/Elefant
								# elif iUnitType == gc.getInfoTypeForString("UNIT_ELEFANT"):
								#    eBonus = gc.getInfoTypeForString("BONUS_IVORY")
								#    self.colorPlots4strategicBonus(pHeadSelectedUnit, eBonus)

								# Great General
								elif iUnitType == gc.getInfoTypeForString("UNIT_GREAT_GENERAL"):
										iBuilding1 = gc.getInfoTypeForString("BUILDING_ROMAN_SHRINE")
										iBuilding2 = gc.getCivilizationInfo(pPlayer.getCivilizationType()).getCivilizationBuildings(gc.getInfoTypeForString("BUILDINGCLASS_HEROIC_EPIC"))
										iBuilding3 = gc.getInfoTypeForString("BUILDING_MILITARY_ACADEMY")
										iBuilding4 = gc.getInfoTypeForString("BUILDING_SIEGESSTATUE")
										iBuilding5 = gc.getInfoTypeForString("BUILDING_SIEGESSAEULE")
										iBuilding6 = gc.getInfoTypeForString("BUILDING_ELEPHANTMONUMENT")
										iBuilding7 = gc.getInfoTypeForString("BUILDING_TRIUMPH")
										(loopCity, pIter) = pPlayer.firstCity(False)
										while loopCity:
												if not loopCity.isNone():
														if pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding1):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding2):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding3):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding4):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding5):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding6):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
														elif pHeadSelectedUnit.canConstruct(loopCity.plot(), iBuilding7):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)


								# Gladiator
								elif iUnitType == gc.getInfoTypeForString("UNIT_GLADIATOR") and not pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_MERCENARY")):
										if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_KONZIL5")) and pTeam.isHasTech(gc.getInfoTypeForString("TECH_GLADIATOR2")):
												iBuilding1 = gc.getInfoTypeForString("BUILDING_STADT")
												iBuilding2 = gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")
												(loopCity, pIter) = pPlayer.firstCity(False)
												while loopCity:
														if not loopCity.isNone():
																if loopCity.isHasBuilding(iBuilding1) and not loopCity.isHasBuilding(iBuilding2):
																		CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Reliquie / Relic
								elif iUnitType == gc.getInfoTypeForString("UNIT_RELIC"):
										iBuilding = gc.getInfoTypeForString("BUILDING_MARTYRION")
										(loopCity, pIter) = pPlayer.firstCity(False)
										while loopCity:
												if not loopCity.isNone():
														if not loopCity.isHasBuilding(iBuilding):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Versorgungskarren / Heldendenkmal
								elif iUnitType == gc.getInfoTypeForString("UNIT_SUPPLY_WAGON"):
										iBuilding = PAE_Unit.getHeldendenkmal(pHeadSelectedUnit)
										if iBuilding != -1:
												(loopCity, pIter) = pPlayer.firstCity(False)
												while loopCity:
														if not loopCity.isNone():
																if not loopCity.isHasBuilding(iBuilding):
																		CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# UNITAI_MISSIONARY = 14
								elif pHeadSelectedUnit.getUnitAIType() == 14:
										pUnit = pHeadSelectedUnit
										iReligion = self.getUnitReligion(pUnit.getUnitType())
										if iReligion != -1:
												(loopCity, pIter) = pPlayer.firstCity(False)
												while loopCity:
														if not loopCity.isNone():
																if not loopCity.isHasReligion(iReligion):
																		CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														(loopCity, pIter) = pPlayer.nextCity(pIter, False)
												# Cities of vassals
												iPlayerTeam = pPlayer.getTeam()
												iRange = gc.getMAX_PLAYERS()
												for iVassal in range(iRange):
														pVassal = gc.getPlayer(iVassal)
														if pVassal.isAlive():
																iVassalTeam = pVassal.getTeam()
																pVassalTeam = gc.getTeam(iVassalTeam)
																if pVassalTeam.isVassal(iPlayerTeam):
																		(loopCity, pIter) = pVassal.firstCity(False)
																		while loopCity:
																				if not loopCity.isNone():
																						if not loopCity.isHasReligion(iReligion):
																								CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
																				(loopCity, pIter) = pVassal.nextCity(pIter, False)

										iKult = self.getUnitKult(pUnit.getUnitType())
										if iKult != -1:
												(loopCity, pIter) = pPlayer.firstCity(False)
												while loopCity:
														if not loopCity.isNone():
																if not loopCity.isHasCorporation(iKult):
																		CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
														(loopCity, pIter) = pPlayer.nextCity(pIter, False)
												# Cities of vassals
												iPlayerTeam = pPlayer.getTeam()
												iRange = gc.getMAX_PLAYERS()
												for iVassal in range(iRange):
														pVassal = gc.getPlayer(iVassal)
														if pVassal.isAlive():
																iVassalTeam = pVassal.getTeam()
																pVassalTeam = gc.getTeam(iVassalTeam)
																if pVassalTeam.isVassal(iPlayerTeam):
																		(loopCity, pIter) = pVassal.firstCity(False)
																		while loopCity:
																				if not loopCity.isNone():
																						if not loopCity.isHasCorporation(iKult):
																								CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
																				(loopCity, pIter) = pVassal.nextCity(pIter, False)

								# Goldkarren | Units Rank/Rang Promo Up
								elif iUnitType == gc.getInfoTypeForString("UNIT_GOLDKARREN") or CvUtil.getScriptData(pHeadSelectedUnit, ["P", "t"]) == "RangPromoUp":
										iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
										iBuilding2 = gc.getInfoTypeForString("BUILDING_PRAEFECTUR")

										(loopCity, pIter) = pPlayer.firstCity(False)
										while loopCity:
												if not loopCity.isNone():
														if loopCity.isCapital() or loopCity.isHasBuilding(iBuilding) or loopCity.isHasBuilding(iBuilding2):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Governor | Statthalter
								elif pHeadSelectedUnit.getUnitClassType() == gc.getInfoTypeForString("UNITCLASS_STATTHALTER") or \
												pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_HERO")):

										iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")

										(loopCity, pIter) = pPlayer.firstCity(False)
										while loopCity:
												if not loopCity.isNone():
														if loopCity.isHasBuilding(iBuilding):
																CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
														# elif loopCity.canConstruct (iBuilding, False, False, True):
														#  CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Legionaries koennen in Kastellen oder MilAks ausgebildet werden (Auxiliari nicht)
								elif pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RANG_ROM_1")) or \
												pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RANG_ROM_LATE_1")):

										if not pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RANG_ROM_11")) and \
														not pHeadSelectedUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RANG_ROM_LATE_10")):

												if pHeadSelectedUnit.getUnitType() not in L.LUnitAuxiliar:
														iBuilding1 = gc.getInfoTypeForString("BUILDING_MILITARY_ACADEMY")
														iBuilding2 = gc.getInfoTypeForString("BUILDING_BARRACKS")

														(loopCity, pIter) = pPlayer.firstCity(False)
														while loopCity:
																if not loopCity.isNone():
																		if loopCity.isHasBuilding(iBuilding1) or loopCity.isHasBuilding(iBuilding2):
																				CyEngine().addColoredPlotAlt(loopCity.getX(), loopCity.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_DARK_GREEN", 1)
																(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								# Praetorianer, Cohortes Urbanae koennen Latifundien bauen
								elif gc.getUnitInfo(pHeadSelectedUnit.getUnitType()).getBuilds(gc.getInfoTypeForString("BUILD_LATIFUNDIUM")):
										# elif iUnitType == gc.getInfoTypeForString("UNIT_PRAETORIAN"):
										if pTeam.isHasTech(gc.getInfoTypeForString("TECH_RESERVISTEN")):
												iMapW = gc.getMap().getGridWidth()
												iMapH = gc.getMap().getGridHeight()
												iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")
												iBuild = gc.getInfoTypeForString("BUILD_LATIFUNDIUM")
												for x in range(iMapW):
														for y in range(iMapH):
																loopPlot = gc.getMap().plot(x, y)
																if loopPlot is not None and not loopPlot.isNone():
																		if loopPlot.getFeatureType() == iDarkIce:
																				continue
																		if loopPlot.isWater() or loopPlot.isPeak() or loopPlot.isCity():
																				continue
																		if loopPlot.getOwner() != iPlayer or loopPlot.getBonusType(iPlayer) == -1:
																				continue
																		if loopPlot.canBuild(iBuild, iPlayer, False):
																				CyEngine().addColoredPlotAlt(x, y, PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)

								# PAE 7.15: Pirates pillage coastal villages (726)
								elif pHeadSelectedUnit.getUnitType() in L.DCaptureFromPirate:
									iX = pHeadSelectedUnit.getX()
									iY = pHeadSelectedUnit.getY()
									# Umkreis von 8 Feldern
									iRange = 8
									for i in range(-iRange, iRange+1):
										for j in range(-iRange, iRange+1):
											loopPlot = plotXY(iX, iY, i, j)
											if loopPlot.isNone() or not loopPlot.isActiveVisible(0): continue
											if loopPlot.isCoastalLand() and loopPlot.getOwner() != iPlayer:
												if loopPlot.getImprovementType() in L.DCottages:
													CyEngine().addColoredPlotAlt(iX+i, iY+j, PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_GREEN", 1)
													# N, O, S, W only
													directions = [(0, 1), (0, -1), (-1, 0), (1, 0)]
													for (dx, dy) in directions:
														loopPlot2 = CyMap().plot(iX+i + dx, iY+j + dy)
														if loopPlot2.isNone(): continue
														if loopPlot2.isWater():
															CyEngine().addColoredPlotAlt(loopPlot2.getX(), loopPlot2.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_DARK_GREEN", 1)


				return False

		def colorPlots4strategicBonus(self, pHeadSelectedUnit, eBonus):
				iPlayer = pHeadSelectedUnit.getOwner()
				pPlayer = gc.getPlayer(iPlayer)

				# PAE VII: Vasall und Team Mitglieder
				iTeam = pPlayer.getTeam()
				pTeam = gc.getTeam(iTeam)
				lTeamPlayer = []
				iRange = gc.getMAX_PLAYERS()
				for i in range(iRange):
					pTmp = gc.getPlayer(i)
					iTmp = pTmp.getTeam()
					if iTmp == iTeam or gc.getTeam(iTmp).isVassal(iTeam):
						lTeamPlayer.append(i)

				eBuilding = -1

				for i in lTeamPlayer:
					pLoopPlayer = gc.getPlayer(i)
					(loopCity, pIter) = pLoopPlayer.firstCity(False)
					while loopCity:
						if eBuilding == -1 or not loopCity.isHasBuilding(eBuilding):

								#iX = loopCity.getX()
								#iY = loopCity.getY()
								# bereits kultivierte Plots
								lPlots = PAE_Cultivation.getCityCultivatedPlots(loopCity, eBonus)
								for p in lPlots:
										if p.getBonusType(-1) == eBonus:
												iImp = p.getImprovementType()
												if iImp != -1 and gc.getImprovementInfo(iImp).isImprovementBonusMakesValid(eBonus):
														#CyEngine().addColoredPlotAlt(iX, iY, PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_RED", 1)
														CyEngine().addColoredPlotAlt(p.getX(), p.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_PALE_RED", 1)
												else:
														CyEngine().addColoredPlotAlt(p.getX(), p.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_ORANGE", 1)

								# kultivierbare Plots
								lPlots = PAE_Cultivation.getCityCultivatablePlots(loopCity, eBonus)
								if lPlots:
										for p in lPlots:
												if p:
													if p.isCity():
														# PAE 7.22: Stadtfeld nur wenn einziger moeglicher Plot
														if len(lPlots) > 1:
															continue
														CyEngine().addColoredPlotAlt(p.getX(), p.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_WHITE", 1)
													else:
														CyEngine().addColoredPlotAlt(p.getX(), p.getY(), PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_HIGHLIGHT_TEXT", 1)

						# else:
						#    CyEngine().addColoredPlotAlt(iX, iY, PlotStyles.PLOT_STYLE_CIRCLE, PlotLandscapeLayers.PLOT_LANDSCAPE_LAYER_RECOMMENDED_PLOTS, "COLOR_PLAYER_PALE_RED", 1)
						(loopCity, pIter) = pLoopPlayer.nextCity(pIter, False)

		def isActionRecommended(self, argsList):
				pUnit = argsList[0]
				iAction = argsList[1]
				# TEST ungueltige Action abgefragt, wo kommt das her.
				if iAction == -1:
						CyInterface().addMessage(CyGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST", (pUnit.getName, iAction)), None, 2, None, ColorTypes(12), 0, 0, False, False)
				elif gc.getActionInfo(iAction).getMissionType() == MissionTypes.MISSION_CONSTRUCT:
						return True
				return False

		def unitCannotMoveInto(self, argsList):
				# ePlayer = argsList[0]
				# iUnitId = argsList[1]
				iPlotX = argsList[2]
				iPlotY = argsList[3]
				###########################################
				# Max Units on a Plot
				# Only available when changed in Assets/PythonCallbackDefines.xml
				pPlot = CyMap().plot(iPlotX, iPlotY)
				iNum = pPlot.getNumUnits()
				# CyInterface().addMessage(CyGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GROWTH",("X",iNum)), None, 2, None, ColorTypes(12), 0, 0, False, False)
				if not pPlot.isWater() and not pPlot.isCity() and iNum >= 14:
						return True
				# --------- end ---------------------------
				return False

		def cannotHandleAction(self, argsList):
				# pPlot = argsList[0]
				# iAction = argsList[1]
				# bTestVisible = argsList[2]
				return False

		# In PythonCallbackDefines.xml wieder deaktiviert, weil es BTS exrem verlangsamt (soll deaktiviert bleiben)
		def canBuild(self, argsList):
				iX, iY, iBuild, iPlayer = argsList

				# Aussenhandelsposten nicht im eigenen Land
				# if iBuild == gc.getInfoTypeForString("BUILD_HANDELSPOSTEN"):
				#  if CyMap().plot(iX, iY).getOwner() != -1:
				#    return 0

				if iBuild == gc.getInfoTypeForString("BUILD_LATIFUNDIUM"):
						if not CyMap().plot(iX, iY).isFlatlands():
								return 0

				elif iBuild == gc.getInfoTypeForString("BUILD_KASTELL") or iBuild in L.LBuildLimes:
						pPlot = CyMap().plot(iX, iY)
						if pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_DARK_ICE"):
								return 0
						if pPlot.isWater() or pPlot.isPeak() or pPlot.isCity():
								return 0
						if pPlot.getImprovementType() != -1:
								return 0
						if iBuild == gc.getInfoTypeForString("BUILD_KASTELL") and not pPlot.isFlatlands():
								return 0
						return 1

				return -1  # Returning -1 means ignore; 0 means Build cannot be performed; 1 or greater means it can

		def cannotFoundCity(self, argsList):
				iPlayer, iPlotX, iPlotY = argsList
				return False

		def cannotSelectionListMove(self, argsList):
				# pPlot = argsList[0]
				# bAlt = argsList[1]
				# bShift = argsList[2]
				# bCtrl = argsList[3]
				return False

		def cannotSelectionListGameNetMessage(self, argsList):
				# eMessage = argsList[0]
				# iData2 = argsList[1]
				# iData3 = argsList[2]
				# iData4 = argsList[3]
				# iFlags = argsList[4]
				# bAlt = argsList[5]
				# bShift = argsList[6]
				return False

		def cannotDoControl(self, argsList):
				# eControl = argsList[0]
				return False

		def canResearch(self, argsList):
				# ePlayer = argsList[0]
				# eTech = argsList[1]
				# bTrade = argsList[2]
				return False

		# PAE 6.10: activated for city states
		def cannotResearch(self, argsList):
				ePlayer = argsList[0]
				eTech = argsList[1]
				# bTrade = argsList[2]

				# city states / Stadtstaaten
				if eTech == gc.getInfoTypeForString("TECH_COLONIZATION"):
						if gc.getTeam(gc.getPlayer(ePlayer).getTeam()).isHasTech(gc.getInfoTypeForString("TECH_CITY_STATE")):
								return True

				return False

		def canDoCivic(self, argsList):
				ePlayer = argsList[0]
				eCivic = argsList[1]
				# Trait Imperialist: Herrscherkult und Imperator von Anfang an / ruler cult right from the beginning
				if ePlayer != -1:
						pPlayer = gc.getPlayer(ePlayer)
						if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_IMPERIALIST")):
								if eCivic == gc.getInfoTypeForString("CIVIC_IMPERATOR") or eCivic == gc.getInfoTypeForString("CIVIC_HERRSCHERKULT"):
										return True
				# --
				return False

		def cannotDoCivic(self, argsList):
				ePlayer = argsList[0]
				# eCivic = argsList[1]

				# Szenarien: Wechsel erst ab einer bestimmten Runde möglich
				sScenarioName = L.sScenarioName
				iRound = gc.getGame().getGameTurn() - gc.getGame().getStartTurn()
				if sScenarioName == "PeloponnesianWarKeinpferd" or sScenarioName == "FirstPunicWar" or sScenarioName == "WarOfDiadochi":
						if not gc.getPlayer(ePlayer).isHuman() and iRound <= 50:
								return True
				if sScenarioName == "480BC" or sScenarioName == "LimesGermanicus":
						if not gc.getPlayer(ePlayer).isHuman() and iRound <= 20:
								return True
				return False

		def canTrain(self, argsList):
				# pCity = argsList[0]
				# eUnit = argsList[1]
				# bContinue = argsList[2]
				# bTestVisible = argsList[3]
				# bIgnoreCost = argsList[4]
				# bIgnoreUpgrades = argsList[5]

				return False

		# Diese funktion ist im PythonCallback.xml AKTIVIERT
		def cannotTrain(self, argsList):
				pCity = argsList[0]
				eUnit = argsList[1]
				bContinue = argsList[2]
				bTestVisible = argsList[3]
				bIgnoreCost = argsList[4]
				# bIgnoreUpgrades = argsList[5]

				# PAE Performance: Einheiten ohne Sonderregel sofort freigeben
				if eUnit not in L.SSpecialUnits:
						return False

				#pUnit = gc.getUnitInfo(eUnit)

				# PAE Trade units
				# PAE 7.24 bIgnoreCost nur beim Aufruesten, da kommt keine Einheit dazu
				if eUnit in L.LTradeUnits and not bIgnoreCost:
						iPlayer = pCity.getOwner()
						pPlayer = gc.getPlayer(iPlayer)
						if not PAE_Trade.canCreateTradeUnit(pPlayer, pCity):
								return True

				# 7.21: KI baut Heiler nur fuer Grenzstaedte, hoechstens einen je Grenzstadt (Unterhalt)
				if eUnit in L.LUnitHealer:
						pPlayer = gc.getPlayer(pCity.getOwner())
						if not pPlayer.isHuman() and not pPlayer.isBarbarian():
								if not PAE_City.isBorderCity(pCity):
										return True
								iAnz = 0
								for iHealer in L.LUnitHealer:
										iAnz += pPlayer.getUnitClassCountPlusMaking(gc.getUnitInfo(iHealer).getUnitClassType())
								# 7.23: einer mehr als Grenzstaedte, damit eine Stadt nachbauen kann, wenn ein Stapel ihren Heiler mitnimmt
								if iAnz >= len(PAE_City.getBorderCities(pCity.getOwner())) + 1:
										return True

				# PAE Emigrants
				if eUnit == L.UNIT_EMIGRANT:
						if pCity.getPopulation() < 6:
								return True
						if pCity.goodHealth() - pCity.badHealth(False) > 0 and pCity.happyLevel() - pCity.unhappyLevel(0) > 0:
								return True

				# KI Rammen Problem
				if eUnit in L.LRammen:
						iPlayer = pCity.getOwner()
						pPlayer = gc.getPlayer(iPlayer)

						# Alt:
						#if pPlayer.getUnitClassCountPlusMaking(gc.getUnitInfo(eUnit).getUnitClassType()) > 10:
						#		return True

						# Neu by Flunky:
						iAnz = pPlayer.getUnitClassCountPlusMaking(gc.getUnitInfo(eUnit).getUnitClassType())
						# check Order Queue in dieser Stadt
						for iOrderCurrentCity in range(pCity.getOrderQueueLength()):
								pOrder = pCity.getOrderFromQueue(iOrderCurrentCity)
								if pOrder.eOrderType == OrderTypes.ORDER_TRAIN and pOrder.iData1 == eUnit:
										iAnz -= 1
										break
						if iAnz >= 10:
								return True

				# Siedler / Settlers
				if eUnit == L.UNIT_SETTLER:
						iPlayer = pCity.getOwner()
						pPlayer = gc.getPlayer(iPlayer)

						# PAE Stadtstaaten / City states (TECH, kein Siedlerbau erlaubt)
						if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_CITY_STATE")):
								return True

						# PAE 7.19.2: Siedler-Limit (statt iMaxPlayerInstances): 1, auf Large/Huge 2
						iMax = 1
						if gc.getMap().getWorldSize() >= gc.getInfoTypeForString("WORLDSIZE_LARGE"):
								iMax = 2
						iUnitClass = gc.getUnitInfo(eUnit).getUnitClassType()
						iAnz = pPlayer.getUnitClassCount(iUnitClass)
						if not bTestVisible:
								iAnz += pPlayer.getUnitClassMaking(iUnitClass)
								if bContinue:
										iAnz -= 1
						if iAnz >= iMax:
								return True

				return False

		def canConstruct(self, argsList):
				# pCity = argsList[0]
				# eBuilding = argsList[1]
				# bContinue = argsList[2]
				# bTestVisible = argsList[3]
				# bIgnoreCost = argsList[4]
				return False

		# Diese funktion ist im PythonCallback.xml AKTIVIERT
		def cannotConstruct(self, argsList):
				pCity = argsList[0]
				eBuilding = argsList[1]
				# bContinue = argsList[2]
				# bTestVisible = argsList[3]
				# bIgnoreCost = argsList[4]

				# PAE Performance: Gebäude ohne Sonderregel sofort freigeben
				if eBuilding not in L.SSpecialBuildings:
						return False

				# Stallungen: Pferd, Kamel, Ele / Stables: horse, camel, ele
				if eBuilding in L.LStrategicBonusBuildings:
						eBonus = gc.getBuildingInfo(eBuilding).getPrereqAndBonus()
						# lPlots = PAE_Cultivation.getCityCultivatedPlots(pCity, eBonus)

						# Ressource muss im Stadtradius sein
						for i in range(gc.getNUM_CITY_PLOTS()):
								p = pCity.getCityIndexPlot(i)
								if p is not None and not p.isNone():
										if p.getBonusType(-1) == eBonus and p.getOwner() == pCity.getOwner():
												iImp = p.getImprovementType()
												if iImp != -1 and gc.getImprovementInfo(iImp).isImprovementBonusMakesValid(eBonus):
														return False

						# Bau uebers Handelsnetz ermoeglichen:
						# if pCity.hasBonus(eBonus) and PAE_Cultivation._bonusIsCultivatableFromCity(pCity.getOwner(), pCity, eBonus, False):
						#    if not lPlots: 
						#        return False

						return True

				# Wasserrad etc. im BuildingInfos.xml als bRiver deklariert
				# elif eBuilding in lRiverBuildings:
				#  if not pCity.plot().isRiver(): return True

				# Akropolis
				elif eBuilding == L.BUILDING_ACROPOLIS:
						# Um die Stadt bzw unter der Stadt muss ein Hill sein
						iRange = 1
						iX = pCity.getX()
						iY = pCity.getY()
						for i in range(-iRange, iRange+1):
								for j in range(-iRange, iRange+1):
										loopPlot = plotXY(iX, iY, i, j)
										if loopPlot is not None and not loopPlot.isNone():
												if loopPlot.isHills():
														return False
						return True

				# Palast / Palace
				elif eBuilding == L.BUILDING_PALACE:
						pPlayer = gc.getPlayer(pCity.getOwner())
						if not gc.getTeam(pPlayer.getTeam()).isHasTech(L.TECH_LEADERSHIP):
								return True
						if not pCity.isHasBuilding(L.BUILDING_STADT):
							if self.getBuildingClassCountPlusOtherCitiesMaking(pPlayer, pCity, eBuilding, L.BUILDINGCLASS_PALACE) > 0:
								return True

				# Ausbildungslager / first type of barracks
				elif eBuilding == L.BUILDING_BARRACKS:
						if not gc.getPlayer(pCity.getOwner()).isCivic(L.CIVIC_BERUFSARMEE):
								return True

				# Aqueducts
				elif eBuilding == L.BUILDING_AQUEDUCT:
						if gc.getPlayer(pCity.getOwner()).getCivilizationType() not in L.LCivsWithAqueduct:
								return True

				# Wonder Gorgan Walls
				elif eBuilding == L.BUILDING_GREAT_WALL_GORGAN:
						pPlayer = gc.getPlayer(pCity.getOwner())
						if gc.getTeam(pPlayer.getTeam()).getAtWarCount(True) < 2:
								return True

				# 7.23: Windofen ab Blasebalg, Geblaeseofen ab Rennofen nicht mehr baubar
				# vorhandene bleiben aktiv, bis der Nachfolger in der Stadt steht
				elif eBuilding == L.BUILDING_WINDOFEN:
						if gc.getTeam(pCity.getTeam()).isHasTech(L.TECH_BLASEBALG):
								return True
				elif eBuilding == L.BUILDING_BLASEBALG:
						if gc.getTeam(pCity.getTeam()).isHasTech(L.TECH_RENNOFEN):
								return True

				# Buildings, die pro Ressource baubar sind
				# PAE 7.24 Limit steht in PAE_City.getBonusBuildingLimit, auch der Inlandsberater zeigt es
				elif eBuilding in [L.BUILDING_SCHMIEDE_BRONZE, L.BUILDING_SCHMIEDE_MESSING, L.BUILDING_GOLDSCHMIED, L.BUILDING_GUSS_IRON]:
						pPlayer = gc.getPlayer(pCity.getOwner())
						# getBuildingClassCountPlusMaking allein geht nicht, sonst wird der Bau in der eigenen Stadt staendig unterbrochen
						iAnzB = self.getBuildingClassCountPlusOtherCitiesMaking(pPlayer, pCity, eBuilding, gc.getBuildingInfo(eBuilding).getBuildingClassType())
						iMax = PAE_City.getBonusBuildingLimit(pPlayer, eBuilding)[0]
						if iMax <= 0 or iAnzB >= iMax:
								return True

				# Palisaden nur wenn Wald im angrenzenden Gebiet ist (5x5)
				elif eBuilding == L.BUILDING_PALISADE:
						iRange = 2
						iX = pCity.getX()
						iY = pCity.getY()
						for i in range(-iRange, iRange+1):
								for j in range(-iRange, iRange+1):
										loopPlot = plotXY(iX, iY, i, j)
										if loopPlot is not None and not loopPlot.isNone():
												if loopPlot.getFeatureType() in L.LPalisadeFeatures:
														return False
						return True

				# PAE 7.15: Religion Kopfsteuer (monotheistische Religionen)
				elif eBuilding == L.BUILDING_REL_STEUER:
						pPlayer = gc.getPlayer(pCity.getOwner())
						iStateReligion = pPlayer.getStateReligion()
						if iStateReligion in L.LMonoReligions:
							iNumReligions = 0
							for i in range(gc.getNumReligionInfos()):
								if pCity.isHasReligion(i):
									iNumReligions += 1
								if iNumReligions > 1:
									return False
						return True

				# PAE 7.17: Bauschutt
				elif eBuilding == L.BUILDING_BAUSCHUTT:
					if pCity.getNumRealBuilding(L.BUILDING_CITY_RUINS) == 0:
						return True

				# 7.19.2 Wunder wieder aufbauen
				elif eBuilding == L.BUILDING_REPAIR_WONDER:
					if not PAE_Disasters.getWonderRuins(pCity):
						return True

				# Buildings, die ihre notwendige Ressource im Stadtradius brauchen
				# Listen stehen auch in PAE_City (!)
				if eBuilding in L.LBonusBuildingsCity:
						if PAE_City.bonusMissingCity(pCity, eBuilding) >= 0:
								return True

				if eBuilding in L.LBonusBuildings3x3:
						if PAE_City.bonusMissingCity3x3(pCity, eBuilding) >= 0:
								return True

				# Standard-Einstellung: alles baubar
				return False

		def canCreate(self, argsList):
				# pCity = argsList[0]
				# eProject = argsList[1]
				# bContinue = argsList[2]
				# bTestVisible = argsList[3]
				return False

		def cannotCreate(self, argsList):
				pCity = argsList[0]
				eProject = argsList[1]
				# bContinue = argsList[2]
				# bTestVisible = argsList[3]

				if eProject == gc.getInfoTypeForString("PROJECT_OLYMPIC_GAMES"):
						if not pCity.isHasReligion(gc.getInfoTypeForString("RELIGION_GREEK")):
								return True

				return False

		def canMaintain(self, argsList):
				# pCity = argsList[0]
				# eProcess = argsList[1]
				# bContinue = argsList[2]
				return False

		def cannotMaintain(self, argsList):
				# pCity = argsList[0]
				# eProcess = argsList[1]
				# bContinue = argsList[2]
				return False

		def AI_chooseTech(self, argsList):
				ePlayer = argsList[0]
				# bFree = argsList[1]
				pPlayer = gc.getPlayer(ePlayer)
				iCiv = pPlayer.getCivilizationType()
				pTeam = gc.getTeam(pPlayer.getTeam())
				iTech = -1
				iBronze = gc.getInfoTypeForString('BONUS_BRONZE')
				iHorse = gc.getInfoTypeForString('BONUS_HORSE')
				iEles = gc.getInfoTypeForString('BONUS_IVORY')
				iCamel = gc.getInfoTypeForString('BONUS_CAMEL')
				# iStone = gc.getInfoTypeForString('BONUS_STONE')
				# iMarble = gc.getInfoTypeForString('BONUS_MARBLE')

				# Hauptabfragen, um nicht zuviele if-Checks zu haben:
				lTechs = []

				# vor Fuehrerschaft
				if not pTeam.isHasTech(gc.getInfoTypeForString('TECH_LEADERSHIP')):

						# 1. Jagd (Lager)
						lTechs.append(gc.getInfoTypeForString('TECH_HUNTING'))
						# 2 Research & first world wonder
						lTechs.append(gc.getInfoTypeForString('TECH_MYSTICISM'))
						# 3+4. Fischen oder Viehzucht
						if pPlayer.countNumCoastalCities() > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_FISHING'))
						else:
							lTechs.append(gc.getInfoTypeForString('TECH_ANIMAL_HUSBANDRY'))
							lTechs.append(gc.getInfoTypeForString('TECH_FENCES'))
						# 5. Bogenschiessen
						lTechs.append(gc.getInfoTypeForString('TECH_ARCHERY'))
						# 6. Fuehrerschaft
						lTechs.append(gc.getInfoTypeForString('TECH_LEADERSHIP'))

				# vor Binnenkolonisierung
				if not pTeam.isHasTech(gc.getInfoTypeForString('TECH_COLONIZATION')):

						# Landwirtschaft (Worker, Farm)
						lTechs.append(gc.getInfoTypeForString('TECH_BRUNNEN'))
						lTechs.append(gc.getInfoTypeForString('TECH_AGRICULTURE'))
						lTechs.append(gc.getInfoTypeForString('TECH_PFLUG'))
						# Viehzucht
						lTechs.append(gc.getInfoTypeForString('TECH_ANIMAL_HUSBANDRY'))
						lTechs.append(gc.getInfoTypeForString('TECH_FENCES'))

						# Staatenbildung (Civic Zentralisierung) und Metall
						lTechs.append(gc.getInfoTypeForString('TECH_POTTERY'))
						lTechs.append(gc.getInfoTypeForString('TECH_METAL_CASTING'))
						lTechs.append(gc.getInfoTypeForString('TECH_METAL_SMELTING'))
						lTechs.append(gc.getInfoTypeForString('TECH_STAATENBILDUNG'))

						# Polytheismus (Monolith und Kleines Orakel)
						lTechs.append(gc.getInfoTypeForString('TECH_SCHAMANISMUS'))
						lTechs.append(gc.getInfoTypeForString('TECH_POLYTHEISM'))

						# Binnenkolonisierung (Siedler)
						lTechs.append(gc.getInfoTypeForString('TECH_COLONIZATION'))


				# vor der BRONZEZEIT
				if not pTeam.isHasTech(gc.getInfoTypeForString('TECH_BRONZE_WORKING')):

						# Egypt und Sumer
						if iCiv == gc.getInfoTypeForString('CIVILIZATION_EGYPT') or iCiv == gc.getInfoTypeForString('CIVILIZATION_SUMERIA'):
							lTechs.append(gc.getInfoTypeForString('TECH_CEREMONIAL'))
							lTechs.append(gc.getInfoTypeForString('TECH_PRIESTHOOD'))
							lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_SUMER'))
							lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_EGYPT'))
							# Papyrus
							lTechs.append(gc.getInfoTypeForString('TECH_FISHING'))
							lTechs.append(gc.getInfoTypeForString('TECH_BOOTSBAU'))

						if pPlayer.countNumCoastalCities() > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_FISHING'))
							lTechs.append(gc.getInfoTypeForString('TECH_BOOTSBAU'))

						# Food
						lTechs.append(gc.getInfoTypeForString('TECH_TAUBENZUCHT'))
						# Quarries
						lTechs.append(gc.getInfoTypeForString('TECH_STEINABBAU'))
						# Priestertum (Civic)
						lTechs.append(gc.getInfoTypeForString('TECH_CEREMONIAL'))
						lTechs.append(gc.getInfoTypeForString('TECH_PRIESTHOOD'))
						# Spearmen und Axemen (+ Forest cut)
						lTechs.append(gc.getInfoTypeForString('TECH_SPEERSPITZEN'))
						lTechs.append(gc.getInfoTypeForString('TECH_BEWAFFNUNG'))
						# Astronomie (Sternwarte)
						lTechs.append(gc.getInfoTypeForString('TECH_MOND'))
						lTechs.append(gc.getInfoTypeForString('TECH_ASTRONOMIE'))
						# Wein, wenn Trauben vorhanden
						if pPlayer.countOwnedBonuses(gc.getInfoTypeForString('BONUS_GRAPES')) > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_WEINBAU'))
						# Waffen
						lTechs.append(gc.getInfoTypeForString('TECH_THE_WHEEL'))
						lTechs.append(gc.getInfoTypeForString('TECH_BEWAFFNUNG'))
						# Erster Kult
						lTechs.append(gc.getInfoTypeForString('TECH_CALENDAR'))
						lTechs.append(gc.getInfoTypeForString('TECH_KULTIVIERUNG'))
						lTechs.append(gc.getInfoTypeForString('TECH_FRUCHTBARKEIT'))

						# Inder
						if (iCiv == gc.getInfoTypeForString('CIVILIZATION_INDIA')):
							lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_HINDU'))

						# Hochkulturen
						lTechs.append(gc.getInfoTypeForString('TECH_WRITING'))
						lTechs.append(gc.getInfoTypeForString('TECH_WRITING2'))

						# Bronze
						lTechs.append(gc.getInfoTypeForString('TECH_MINING'))
						lTechs.append(gc.getInfoTypeForString('TECH_BRONZE_WORKING'))

				# vor der EISENZEIT
				if not pTeam.isHasTech(gc.getInfoTypeForString('TECH_IRON_WORKING')):

						# Civs shall get their neighbour religion at least in bronze age
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_EGYPT'))
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_SUMER'))
						# Hochkulturen
						lTechs.append(gc.getInfoTypeForString('TECH_ZAHLENSYSTEME'))
						lTechs.append(gc.getInfoTypeForString('TECH_GEOMETRIE'))
						# Warenhandel und Strassen
						lTechs.append(gc.getInfoTypeForString('TECH_WARENHANDEL'))
						lTechs.append(gc.getInfoTypeForString('TECH_THE_WHEEL2'))
						# Bauwerke und Versklavung
						lTechs.append(gc.getInfoTypeForString('TECH_MASONRY'))
						lTechs.append(gc.getInfoTypeForString('TECH_HOLZWEHRANLAGEN'))
						lTechs.append(gc.getInfoTypeForString('TECH_KONSERVIERUNG'))
						lTechs.append(gc.getInfoTypeForString('TECH_ENSLAVEMENT'))
						# Weitere Basics
						lTechs.append(gc.getInfoTypeForString('TECH_TEMPELWIRTSCHAFT'))
						lTechs.append(gc.getInfoTypeForString('TECH_BLASEBALG'))
						lTechs.append(gc.getInfoTypeForString('TECH_MEDICINE2'))
						lTechs.append(gc.getInfoTypeForString('TECH_CODEX'))
						lTechs.append(gc.getInfoTypeForString('TECH_MASONRY2'))
						lTechs.append(gc.getInfoTypeForString('TECH_SCHMIEDEKUNST'))

						if pPlayer.countNumCoastalCities() > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_FISHING'))
							lTechs.append(gc.getInfoTypeForString('TECH_BOOTSBAU'))

						# Streitwagen
						if pPlayer.countOwnedBonuses(gc.getInfoTypeForString('BONUS_HORSE')) > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_THE_WHEEL3'))

						lTechs.append(gc.getInfoTypeForString('TECH_SOELDNERTUM'))

						# Griechen
						if pTeam.isHasTech(gc.getInfoTypeForString('TECH_GREEK')):
							lTechs.append(gc.getInfoTypeForString('TECH_ASTROLOGIE'))
							lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_GREEK'))

						lTechs.append(gc.getInfoTypeForString('TECH_ARCHERY2'))

						# Perser
						if iCiv == gc.getInfoTypeForString('CIVILIZATION_PERSIA') or iCiv == gc.getInfoTypeForString('CIVILIZATION_ASSYRIA'):
							lTechs.append(gc.getInfoTypeForString('TECH_ASTROLOGIE'))
							lTechs.append(gc.getInfoTypeForString('TECH_DUALISMUS'))

						# Streitaxt
						lTechs.append(gc.getInfoTypeForString('TECH_BEWAFFNUNG2'))

						# Schiffsbau
						if pPlayer.countNumCoastalCities() > 0:
							lTechs.append(gc.getInfoTypeForString('TECH_SCHIFFSBAU'))

						# Religionen
						lTechs.append(gc.getInfoTypeForString('TECH_ASTROLOGIE'))
						lTechs.append(gc.getInfoTypeForString('TECH_MANTIK'))
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_CELTIC'))
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_NORDIC'))
						lTechs.append(gc.getInfoTypeForString('TECH_HEILIGER_ORT'))
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_PHOEN'))

						# Bessere Waffen
						lTechs.append(gc.getInfoTypeForString('TECH_BRANDSCHATZEN'))
						lTechs.append(gc.getInfoTypeForString('TECH_BEWAFFNUNG3'))
						lTechs.append(gc.getInfoTypeForString('TECH_ARCHERY3'))
						# Basics
						lTechs.append(gc.getInfoTypeForString('TECH_DEFENCES'))
						lTechs.append(gc.getInfoTypeForString('TECH_IRRIGATION'))
						lTechs.append(gc.getInfoTypeForString('TECH_AGRICULTURE2'))

						# Eisenverarbeitung
						lTechs.append(gc.getInfoTypeForString('TECH_IRON_WORKING'))

				# Dies kommt ganz unten nochmal vor
				if len(lTechs):
					for iTech in lTechs:
						if not pTeam.isHasTech(iTech):
							if pPlayer.canResearch(iTech, False):
								return iTech

				# Ab nun freie Entscheidung der KI (bis auf Ausnahmen)

				# --- Eisenzeit ---

				# Judentum
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_ISRAEL'):
						if not pTeam.isHasTech(gc.getInfoTypeForString('TECH_MONOTHEISM')):
								if pTeam.isHasTech(gc.getInfoTypeForString('TECH_IRON_WORKING')):
										iTech = gc.getInfoTypeForString('TECH_BELAGERUNG')
										if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
												return iTech
										iTech = gc.getInfoTypeForString('TECH_BUCHSTABEN')
										if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
												return iTech
										iTech = gc.getInfoTypeForString('TECH_THEOKRATIE')
										if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
												return iTech
										iTech = gc.getInfoTypeForString('TECH_ALPHABET')
										if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
												return iTech
										iTech = gc.getInfoTypeForString('TECH_MONOTHEISM')
										if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
												return iTech

				# Kriegstechs
				if pTeam.getAtWarCount(True) > 0:
						lTechs.append(gc.getInfoTypeForString('TECH_BELAGERUNG'))
						lTechs.append(gc.getInfoTypeForString('TECH_TORSION'))

				# Camels / Kamele
				if pPlayer.getNumAvailableBonuses(iCamel) > 0:
						lTechs.append(gc.getInfoTypeForString('TECH_KAMELZUCHT'))

				# Eledome
				if pPlayer.getNumAvailableBonuses(iCamel) > 0:
						lTechs.append(gc.getInfoTypeForString('TECH_ELEFANTENZUCHT'))

				# Seefahrt
				if pPlayer.countNumCoastalCities() > 3:
						lTechs.append(gc.getInfoTypeForString('TECH_COLONIZATION2'))
						lTechs.append(gc.getInfoTypeForString('TECH_RUDERER2'))
						lTechs.append(gc.getInfoTypeForString('TECH_HANDELSSCHIFFE'))
						lTechs.append(gc.getInfoTypeForString('TECH_RUDERER3'))
						lTechs.append(gc.getInfoTypeForString('TECH_KARTOGRAPHIE'))
						lTechs.append(gc.getInfoTypeForString('TECH_KARTEN'))
						lTechs.append(gc.getInfoTypeForString('TECH_HELLENISMUS'))
						lTechs.append(gc.getInfoTypeForString('TECH_KUESTE'))

				# Geldwesen
				lTechs.append(gc.getInfoTypeForString('TECH_MUENZEN'))
				lTechs.append(gc.getInfoTypeForString('TECH_CURRENCY'))
				lTechs.append(gc.getInfoTypeForString('TECH_BANKWESEN'))

				# Heroen
				lTechs.append(gc.getInfoTypeForString('TECH_GLADIATOR'))

				# Wissen
				lTechs.append(gc.getInfoTypeForString('TECH_LIBRARY'))

				# Wunder
				# Mauern von Babylon
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_BABYLON'):
						lTechs.append(gc.getInfoTypeForString('TECH_CONSTRUCTION'))
				# Artemistempel
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_LYDIA'):
						lTechs.append(gc.getInfoTypeForString('TECH_BAUKUNST'))
				# Ninive
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_ASSYRIA'):
						lTechs.append(gc.getInfoTypeForString('TECH_CONSTRUCTION'))
						lTechs.append(gc.getInfoTypeForString('TECH_PHILOSOPHY'))
				# 1000 Saeulen
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_PERSIA'):
						lTechs.append(gc.getInfoTypeForString('TECH_KUNST'))
						lTechs.append(gc.getInfoTypeForString('TECH_MOSAIK'))

				# CIV - Trennung: zB Religionen
				# Buddhismus
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_INDIA'):
						lTechs.append(gc.getInfoTypeForString('TECH_MEDITATION'))
						lTechs.append(gc.getInfoTypeForString('TECH_ASKESE'))

				# Roman Gods
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_ROME'):
						lTechs.append(gc.getInfoTypeForString('TECH_THEOKRATIE'))
						lTechs.append(gc.getInfoTypeForString('TECH_RELIGION_ROME'))

				# Voelkerspezifisches Wissen
				# Perser
				if iCiv == gc.getInfoTypeForString('CIVILIZATION_PERSIA'):
						lTechs.append(gc.getInfoTypeForString('TECH_PERSIAN_ROAD'))

				# Griechen
				if pTeam.isHasTech(gc.getInfoTypeForString('TECH_GREEK')):
						lTechs.append(gc.getInfoTypeForString('TECH_ARMOR'))
						lTechs.append(gc.getInfoTypeForString('TECH_PHALANX'))


				# Roemer
				if pTeam.isHasTech(gc.getInfoTypeForString('TECH_ROMAN')):
						lTechs.append(gc.getInfoTypeForString('TECH_CORVUS'))
						lTechs.append(gc.getInfoTypeForString('TECH_MANIPEL'))
						lTechs.append(gc.getInfoTypeForString('TECH_PILUM'))
						lTechs.append(gc.getInfoTypeForString('TECH_MARIAN_REFORM'))
						lTechs.append(gc.getInfoTypeForString('TECH_CALENDAR2'))
						lTechs.append(gc.getInfoTypeForString('TECH_ROMAN_ROADS'))
						lTechs.append(gc.getInfoTypeForString('TECH_FEUERWEHR'))
						lTechs.append(gc.getInfoTypeForString('TECH_LORICA_SEGMENTATA'))


				if len(lTechs):
					for iTech in lTechs:
						if not pTeam.isHasTech(iTech):
							if pPlayer.canResearch(iTech, False):
								return iTech

				return TechTypes.NO_TECH

		def AI_chooseProduction(self, argsList):
				pCity = argsList[0]
				iOwner = pCity.getOwner()

				# Barbs ausgeschlossen
				if iOwner == gc.getBARBARIAN_PLAYER():
						return False

				pPlayer = gc.getPlayer(iOwner)
				eCiv = gc.getCivilizationInfo(pPlayer.getCivilizationType())
				pTeam = gc.getTeam(pPlayer.getTeam())

				# AI soll sofort Palast bauen, wenn baubar
				# if pPlayer.getCapitalCity().getID() == -1:
				#pCapital = pPlayer.getCapitalCity()
				# if pCapital is None or pCapital.isNone():
				#    iBuilding = gc.getInfoTypeForString("BUILDING_PALACE")
				#    iBuilding = eCiv.getCivilizationBuildings(iBuilding)
				#    if pCity.canConstruct(iBuilding, 0, 0, 0):
				#        bDoIt = True
				#        # Stadtproduktionen durchgehen
				#        (loopCity, pIter) = pPlayer.firstCity(False)
				#        while loopCity:
				#            if loopCity.getProductionBuilding() == iBuilding:
				#                bDoIt = False
				#                break
				#            (loopCity, pIter) = pPlayer.nextCity(pIter, False)
				#        if bDoIt:
				#            pCity.pushOrder(OrderTypes.ORDER_CONSTRUCT, iBuilding, -1, False, False, False, True)
				#            return True

				# Projects
				bDoIt = True
				# Stadtproduktionen durchgehen
				(loopCity, pIter) = pPlayer.firstCity(False)
				while loopCity:
						if loopCity.isProductionProject():
								bDoIt = False
								break
						(loopCity, pIter) = pPlayer.nextCity(pIter, False)
				if bDoIt:
						iProject = -1
						# Seidenstrasse: wenn Zugang zu Seide
						iProjectX = gc.getInfoTypeForString("PROJECT_SILKROAD")
						if pCity.canCreate(iProjectX, 0, 0) and not pCity.isProductionProject():
								iBonus = gc.getInfoTypeForString("BONUS_SILK")
								if pCity.hasBonus(iBonus):
										iProject = iProjectX
								elif pTeam.isHasTech(gc.getInfoTypeForString("TECH_DEFENCES")):
										iProject = iProjectX

						# Antonius Kloster: wenn die Staatsreligion das Christentum ist
						iProjectX = gc.getInfoTypeForString("PROJECT_ANTONIUS_KLOSTER")
						if pCity.canCreate(iProjectX, 0, 0) and not pCity.isProductionProject():
								iReligion = gc.getInfoTypeForString("RELIGION_CHRISTIANITY")
								if pPlayer.getStateReligion() == iReligion:
										iProject = iProjectX

						# Akasha Chronik
						iProjectX = gc.getInfoTypeForString("PROJECT_AKASHA_CHRONIK")
						if pCity.canCreate(iProjectX, 0, 0) and not pCity.isProductionProject():
								iReligion = gc.getInfoTypeForString("RELIGION_HINDUISM")
								if pPlayer.getStateReligion() == iReligion:
										iProject = iProjectX

						# Olympische Spiele
						iProjectX = gc.getInfoTypeForString("PROJECT_OLYMPIC_GAMES")
						if pCity.canCreate(iProjectX, 0, 0) and not pCity.isProductionProject():
								iReligion = gc.getInfoTypeForString("RELIGION_GREEK")
								if pPlayer.getStateReligion() == iReligion:
										iProject = iProjectX

						# Projekt in Auftrag geben
						if iProject != -1:
								pCity.pushOrder(OrderTypes.ORDER_CREATE, iProject, -1, False, False, True, False)
								return True

				# PAE 7.19.1: Haendler fuer einen Handelsposten (736) bauen, wenn eine neue Ressource in der Naehe herrenlos ist
				# und kein Haendler ohne Handelsroute unterwegs ist oder gebaut wird
				if PAE_Unit.getHandelspostenPlot_AI(iOwner, pCity.plot(), None) is not None:
						iUnit = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANT"))
						if iUnit != -1 and pCity.canTrain(iUnit, 0, 0):
								bUnit = False
								(loopUnit, pIter) = pPlayer.firstUnit(False)
								while loopUnit:
										if loopUnit.getUnitType() in L.LTradeUnits and loopUnit.getDomainType() == DomainTypes.DOMAIN_LAND and not int(CvUtil.getScriptData(loopUnit, ["autA", "t"], 0)):
												bUnit = True
												break
										(loopUnit, pIter) = pPlayer.nextUnit(pIter, False)
								if not bUnit:
										(loopCity, pIter) = pPlayer.firstCity(False)
										while loopCity:
												if loopCity.getProductionUnit() in L.LTradeUnits:
														bUnit = True
														break
												(loopCity, pIter) = pPlayer.nextCity(pIter, False)
								if not bUnit:
										pCity.pushOrder(OrderTypes.ORDER_TRAIN, iUnit, -1, False, False, True, False)
										return True

				# Einheitenproduktion -----------
				# Aber erst ab Pop 5
				if pCity.getPopulation() > 4:
						# Bei Goldknappheit, Haendler in Auftrag geben (50%)
						if pCity.getPopulation() > 5:
								if pPlayer.getGold() < 500:
										if pPlayer.calculateGoldRate() < 5:
												# PAE 7.21: nur ein Haendler gleichzeitig ohne Route und nur wenn eine lohnende Route existiert
												if CvUtil.myRandom(2, "ai_build_merchant") == 1 and not PAE_Trade.hasIdleMerchant_AI(pPlayer):
														iUnit = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANTMAN"))
														if iUnit != -1 and pCity.canTrain(iUnit, 0, 0):
																# 7.23 keine Schiffe, solange Barbarenstaedte in der Naehe zu erobern sind
																if not pCity.AI_isBarbConquestNear() and PAE_Trade.findTradeRoute_AI(iOwner, pCity.plot(), True, iUnit) is not None:
																		pCity.pushOrder(OrderTypes.ORDER_TRAIN, iUnit, -1, False, False, True, False)
																		return True
														iUnit = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANT"))
														if iUnit != -1 and pCity.canTrain(iUnit, 0, 0):
																pArea = pCity.area()
																if pArea.getNumCities() > 1:
																		if pArea.getNumTiles() > pArea.getNumOwnedTiles() * 2:
																				if PAE_Trade.findTradeRoute_AI(iOwner, pCity.plot(), False, iUnit) is not None:
																						pCity.pushOrder(OrderTypes.ORDER_TRAIN, iUnit, -1, False, False, True, False)
																						return True

						# Sonstige spezielle Einheiten
						iRand = CvUtil.myRandom(10, "ai_build_div")
						# Chance of 20%
						if iRand < 2:
								lUnit = []
								# Inselstadt soll nur Handelsschiffe bauen
								Plots = 0
								for i in range(3):
										for j in range(3):
												loopPlot = gc.getMap().plot(pCity.getX() + i - 1, pCity.getY() + j - 1)
												if loopPlot is not None and not loopPlot.isNone():
														if not loopPlot.isWater():
																Plots = Plots + 1
								if Plots < 7:
										lUnit.append(eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_CARVEL_TRADE")))
										lUnit.append(eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANTMAN")))
								else:
										if pPlayer.isStateReligion():
												lUnit.append(eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_INQUISITOR")))
										lUnit.extend([
												eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANT")),
												eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANTMAN")),
												eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_SUPPLY_WAGON")),
												eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_CARAVAN"))
										])
										if pCity.getPopulation() > 5:
												lUnit.append(eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_HORSE")))
										lUnit.append(eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_SUPPLY_FOOD")))

								# 7.23 keine Schiffe, solange Barbarenstaedte in der Naehe zu erobern sind
								if pCity.AI_isBarbConquestNear():
										lUnit = [iUnit for iUnit in lUnit if iUnit != -1 and gc.getUnitInfo(iUnit).getDomainType() != DomainTypes.DOMAIN_SEA]

								# Unit already exists
								for iUnit in lUnit:
										# PAE 7.19.2: fuer jede Einheit neu pruefen (vorher wurde nach der ersten vorhandenen Einheit keine weitere mehr gebaut)
										bUnit = False
										# 7.21: im Krieg mehr Versorgungskarren fuer Angriffsstacks, je 4 Staedte einer
										if iUnit == eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_SUPPLY_WAGON")) and pTeam.getAtWarCount(True) > 0:
												if pCity.canTrain(iUnit, 0, 0) and pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_SUPPLY_WAGON")) < max(1, pPlayer.getNumCities() / 4):
														pCity.pushOrder(OrderTypes.ORDER_TRAIN, iUnit, -1, False, False, True, False)
														return True
												continue
										if pCity.canTrain(iUnit, 0, 0):
												# if there is a Unit, don't Build one
												(pUnit, pIter) = pPlayer.firstUnit(False)
												while pUnit:
														if pUnit.getUnitType() == iUnit:
																bUnit = True
																break
														(pUnit, pIter) = pPlayer.nextUnit(pIter, False)
												if not bUnit:
														# Stadtproduktion durchgehen
														(loopCity, pIter) = pPlayer.firstCity(False)
														while loopCity:
																if not loopCity.isNone() and loopCity.getOwner() == iOwner:  # only valid cities
																		if loopCity.isProductionUnit():
																				if loopCity.getProductionUnit() == iUnit:
																						bUnit = True
																						break
																(loopCity, pIter) = pPlayer.nextCity(pIter, False)
														# PAE 7.24 Handelsschiff nur, wenn es von hier aus eine lohnende Route gibt
														if not bUnit and iUnit in L.LTradeUnits and gc.getUnitInfo(iUnit).getDomainType() == DomainTypes.DOMAIN_SEA:
																if PAE_Trade.findTradeRoute_AI(iOwner, pCity.plot(), True, iUnit) is None:
																		bUnit = True
														# Auf zur Produktion
														if not bUnit:
																pCity.pushOrder(OrderTypes.ORDER_TRAIN, iUnit, -1, False, False, True, False)
																return True
				return False

		# global
		def AI_unitUpdate(self, argsList):
				pUnit = argsList[0]
				iOwner = pUnit.getOwner()
				pOwner = gc.getPlayer(iOwner)
				pTeam = gc.getTeam(pOwner.getTeam())
				# eCiv = gc.getCivilizationInfo(pOwner.getCivilizationType())
				iBarbarianPlayer = gc.getBARBARIAN_PLAYER()
				pPlot = pUnit.plot()

				# ***TEST CTD*** (Units debugging)
				#import os
				#fLog = open(os.path.join(os.path.expanduser("~"), "PAE_CTD.log"), "a")
				#fLog.write("T%d P%d %s ID%d [%d,%d] AI%d\n" % (gc.getGame().getGameTurn(), iOwner, gc.getUnitInfo(pUnit.getUnitType()).getType(), pUnit.getID(), pUnit.getX(), pUnit.getY(), pUnit.getUnitAIType()))
				#fLog.close()

				if not pOwner.isHuman():
						iUnitType = pUnit.getUnitType()
						lCities = None

						# PAE AI Unit Instances (better turn time)
						tKey = (iOwner, gc.getGame().getGameTurn())
						if self.PAE_AI_Slaves_Owner != tKey:
								self.PAE_AI_Slaves_Owner = tKey
								self.PAE_AI_Cities_Slaves = []
								self.PAE_AI_Cities_Slavemarket = []

						# Hunter (771): Lager oder Beobachtungsturm
						if iUnitType == gc.getInfoTypeForString("UNIT_HUNTER"):
								# Lager / Camp
								#if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HUNTING")):
								#		if pPlot.getOwner() == pUnit.getOwner() and pPlot.getImprovementType() == -1:
								#				if pPlot.isCultureRangeCity(iOwner, 2) and pPlot.getFeatureType() in L.LForests:
								#						pPlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_CAMP"))
								#						pUnit.finishMoves()
								#						return True
								# Beobachtungsturm / Look-out
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HOLZWEHRANLAGEN")):
										if pPlot.isHills() and pPlot.getImprovementType() == -1 and pPlot.getBonusType(-1) == -1 and not pPlot.isCity():
												if pPlot.getOwner() == -1 or pPlot.getOwner() == pUnit.getOwner() and not pPlot.isCultureRangeCity(iOwner, 2):
														# Check, ob im Umkreis Türme sind
														bTurm = False
														eTurm = gc.getInfoTypeForString("IMPROVEMENT_TURM")
														iRange = 3
														iX = pPlot.getX()
														iY = pPlot.getY()
														for i in range(-iRange, iRange+1):
																for j in range(-iRange, iRange+1):
																		loopPlot = plotXY(iX, iY, i, j)
																		if loopPlot is not None and not loopPlot.isNone():
																				if loopPlot.getImprovementType() == eTurm:
																						bTurm = True
																						break
																if bTurm: break

														if not bTurm:
																pPlot.setImprovementType(eTurm)
																pUnit.finishMoves()
																return True

								# 7.19.1: Jaeger bleibt befestigt neben einer Stadt (3x3). Wilde Tiere greifen ihn an,
								# die Beute bringt Nahrung in die Stadt (PAE_Unit.huntingResult). Kein Kundschaften, je Stadt ein Jaeger.
								if iOwner != iBarbarianPlayer and pUnit.getGroup().getNumUnits() == 1:
										iX = pUnit.getX()
										iY = pUnit.getY()
										iArea = pPlot.getArea()
										pTargetCity = None
										pNearestCity = None
										iBestDist = -1
										iNearestDist = -1
										for loopCity in CvUtil.getCities(pOwner):
												if loopCity.plot().getArea() != iArea:
														continue
												iDist = plotDistance(iX, iY, loopCity.getX(), loopCity.getY())
												if iNearestDist == -1 or iDist < iNearestDist:
														iNearestDist = iDist
														pNearestCity = loopCity
												# steht bei dieser Stadt schon ein anderer Jaeger?
												bOtherHunter = False
												for i in range(-1, 2):
														for j in range(-1, 2):
																loopPlot = plotXY(loopCity.getX(), loopCity.getY(), i, j)
																if loopPlot is not None and not loopPlot.isNone():
																		for k in range(loopPlot.getNumUnits()):
																				loopUnit = loopPlot.getUnit(k)
																				if loopUnit.getOwner() == iOwner and loopUnit.getUnitType() == iUnitType and loopUnit.getID() != pUnit.getID():
																						bOtherHunter = True
																						break
																if bOtherHunter:
																		break
														if bOtherHunter:
																break
												if not bOtherHunter and (iBestDist == -1 or iDist < iBestDist):
														iBestDist = iDist
														pTargetCity = loopCity
										# alle Staedte haben schon einen Jaeger: zur naechsten
										if pTargetCity is None:
												pTargetCity = pNearestCity

										if pTargetCity is not None:
												# 7.19.1: Jagd - wildes Tier im Jagdradius der Stadt (PAE_Unit.getHuntingDistance, 4 bzw. 8 Felder) angreifen,
												# wenn die Chancen gut sind (Jaeger mind. 30 % staerker, hoechstens 30 % beschaedigt). Danach kehrt er von selbst zum Standfeld zurueck.
												# Bei mehreren Tieren das naechste, bei gleicher Entfernung das schwaechste.
												if pUnit.getDamage() < 30 and pUnit.canAttack():
														iHunterStr = pUnit.baseCombatStr() * 100 * pUnit.currHitPoints() / max(1, pUnit.maxHitPoints())
														iHuntRange = PAE_Unit.getHuntingDistance()
														pPrey = None
														iPreyStr = -1
														iPreyDist = -1
														for i in range(-iHuntRange, iHuntRange + 1):
																for j in range(-iHuntRange, iHuntRange + 1):
																		loopPlot = plotXY(pTargetCity.getX(), pTargetCity.getY(), i, j)
																		if loopPlot is None or loopPlot.isNone() or loopPlot.isCity() or loopPlot.isWater():
																				continue
																		if loopPlot.getNumUnits() == 0 or loopPlot.getArea() != iArea:
																				continue
																		# nur Felder, auf denen ausschliesslich Tiere stehen; das staerkste zaehlt
																		iStr = 0
																		for k in range(loopPlot.getNumUnits()):
																				loopUnit = loopPlot.getUnit(k)
																				if not loopUnit.isAnimal():
																						iStr = -1
																						break
																				iStr = max(iStr, loopUnit.currCombatStr(loopPlot, pUnit))
																		if iStr > 0 and iHunterStr * 10 >= iStr * 13:
																				iDist = plotDistance(iX, iY, loopPlot.getX(), loopPlot.getY())
																				if pPrey is None or iDist < iPreyDist or (iDist == iPreyDist and iStr < iPreyStr):
																						pPrey = loopPlot
																						iPreyStr = iStr
																						iPreyDist = iDist
														if pPrey is not None:
																pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pPrey.getX(), pPrey.getY(), 0, False, False, MissionAITypes.NO_MISSIONAI, pPrey, pUnit)
																if not pUnit.isDead():
																		pUnit.finishMoves()
																return True

												# Standfeld: eigenes Landfeld neben der Stadt, Wald und Huegel bevorzugt, nicht unnoetig umziehen
												pBestPlot = None
												iBestValue = -1
												for i in range(-1, 2):
														for j in range(-1, 2):
																loopPlot = plotXY(pTargetCity.getX(), pTargetCity.getY(), i, j)
																if loopPlot is None or loopPlot.isNone():
																		continue
																if loopPlot.isCity() or loopPlot.isWater() or loopPlot.isPeak() or loopPlot.getOwner() != iOwner:
																		continue
																iValue = 10
																if loopPlot.getFeatureType() in L.LForests:
																		iValue += 5
																if loopPlot.isHills():
																		iValue += 3
																if loopPlot.getX() == iX and loopPlot.getY() == iY:
																		iValue += 4
																if iValue > iBestValue:
																		iBestValue = iValue
																		pBestPlot = loopPlot

												if pBestPlot is not None:
														if pBestPlot.getX() == iX and pBestPlot.getY() == iY:
																pUnit.getGroup().pushMission(MissionTypes.MISSION_FORTIFY, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pPlot, pUnit)
														else:
																pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pBestPlot.getX(), pBestPlot.getY(), 0, False, False, MissionAITypes.NO_MISSIONAI, pBestPlot, pUnit)
														# Zuege immer verbrauchen (auch wenn kein Weg gefunden wurde), sonst ruft die DLL AI_update erneut auf
														pUnit.finishMoves()
														return True

						# 7.21: Angriffsstack in eigener Stadt nimmt einen freien Versorgungskarren mit, sonst einen ueberzaehligen Heiler
						if iOwner != iBarbarianPlayer and pPlot.isCity() and pPlot.getOwner() == iOwner:
								self.doAttackStackTakeHealer_AI(pUnit, pPlot)

						# 7.21: Heiler stehen in Grenzstaedten, je Stadt einer
						if iUnitType in L.LUnitHealer and iOwner != iBarbarianPlayer and not pUnit.isCargo() and not pPlot.isWater():
								if self.doHealerCity_AI(pUnit, pPlot, pOwner):
										return True

						# 7.19.2: Versorgungskarren, der keinem Stack angehoert: je Stadt hoechstens einer, keine Reserve.
						# Ueberzaehlige fahren zur naechsten eigenen Stadt ohne Karren; gibt es keine, wird der Karren aufgeloest.
						# Karren in einem Stack mit anderen Einheiten bleiben der DLL ueberlassen.
						if iUnitType == gc.getInfoTypeForString("UNIT_SUPPLY_WAGON") and iOwner != iBarbarianPlayer and not pUnit.isCargo() and not pPlot.isWater():
								pGroup = pUnit.getGroup()
								bStack = False
								lOtherWagons = []
								for i in range(pGroup.getNumUnits()):
										loopUnit = pGroup.getUnitAt(i)
										if loopUnit.getUnitType() != iUnitType:
												bStack = True
												break
										if loopUnit.getID() != pUnit.getID():
												lOtherWagons.append(loopUnit)
								if not bStack:
										# Gruppen nur aus Karren lassen sich in Python nicht teilen: nur der Kopf bleibt
										for loopUnit in lOtherWagons:
												loopUnit.kill(True, -1)

										# eigene Stadt ohne weiteren freien Karren: der Stadt-Karren, die DLL entscheidet weiter (z. B. Anschluss an einen Stack)
										if pPlot.isCity() and pPlot.getOwner() == iOwner and not self.hasOtherFreeSupplyWagon(pPlot, pUnit, True):
												return False

										# sonst zur naechsten eigenen Stadt (gleiche Landmasse) ohne freien Karren
										iX = pUnit.getX()
										iY = pUnit.getY()
										pTargetCity = None
										iBestDist = -1
										for loopCity in CvUtil.getCities(pOwner):
												if loopCity.plot().getArea() != pPlot.getArea():
														continue
												if loopCity.getX() == iX and loopCity.getY() == iY:
														continue
												if self.hasOtherFreeSupplyWagon(loopCity.plot(), pUnit):
														continue
												iDist = plotDistance(iX, iY, loopCity.getX(), loopCity.getY())
												if iBestDist == -1 or iDist < iBestDist:
														iBestDist = iDist
														pTargetCity = loopCity
										if pTargetCity is not None:
												pGroup.pushMission(MissionTypes.MISSION_MOVE_TO, pTargetCity.getX(), pTargetCity.getY(), 0, False, False, MissionAITypes.NO_MISSIONAI, pTargetCity.plot(), pUnit)
												if not pUnit.isDead():
														pUnit.finishMoves()
												return True

										# alle Staedte haben schon einen Karren: aufloesen
										pUnit.kill(True, -1)
										return True

						# Worker (771): Schürflager
						#if iUnitType == gc.getInfoTypeForString("UNIT_WORKER"):
						#		if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_MINING")):
						#				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_METAL_SMELTING")):
						#						if pPlot.getOwner() == pUnit.getOwner():
						#								iLager = gc.getInfoTypeForString("IMPROVEMENT_ORE_CAMP")
						#								eBonus = pPlot.getBonusType(iOwner)
						#								if eBonus != -1 and gc.getImprovementInfo(iLager).isImprovementBonusMakesValid(eBonus): #and pPlot.getImprovementType() != iLager
						#										pPlot.setImprovementType(iLager)
						#										pUnit.finishMoves()
						#										return True


						# Barbs -------------------------
						if iUnitType == gc.getInfoTypeForString("UNIT_TREIBGUT"):
								# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_TEST", ("TreibgutAI",)), None, 2, None, ColorTypes(11), pUnit.getX(), pUnit.getY(), False, False)
								PAE_Unit.move2nextPlot(pUnit, True)
								pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								return True
						elif iUnitType == gc.getInfoTypeForString("UNIT_STRANDGUT"):
								# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 15, CyTranslator().getText("TXT_KEY_MESSAGE_TEST", ("StrandgutAI",)), None, 2, None, ColorTypes(11), pUnit.getX(), pUnit.getY(), False, False)
								if CvUtil.myRandom(20, "entferne_Strandgut") < 2:
										pUnit.kill(True, -1)
								else:
										pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								return True
						elif iUnitType == gc.getInfoTypeForString("UNIT_SEEVOLK"):  # and pUnit.plot().isCity():
								if pUnit.canUnloadAll():
										if pUnit.plot().getOwner() != -1:
												pUnit.doCommand(CommandTypes.COMMAND_UNLOAD_ALL, 0, 0)
										else:
												iRange = 1
												iX = pUnit.plot().getX()
												iY = pUnit.plot().getY()
												for i in range(-iRange, iRange+1):
														for j in range(-iRange, iRange+1):
																loopPlot = plotXY(iX, iY, i, j)
																if loopPlot is not None and not loopPlot.isNone():
																		if loopPlot.getNumUnits():
																				if loopPlot.getUnit(0) != None and loopPlot.getUnit(0).getOwner() != pUnit.getOwner():
																						pUnit.doCommand(CommandTypes.COMMAND_UNLOAD_ALL, 0, 0)
								if not pUnit.hasCargo():
										pUnit.kill(True, -1)
										return True

						if iOwner == iBarbarianPlayer:
								# Barbs vom FortDefence
								iPromo = gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS")  # Moves -1
								iPromo2 = gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS2")  # Moves -2
								if pUnit.getUnitAIType() == UnitAITypes.UNITAI_CITY_DEFENSE or pUnit.isHasPromotion(iPromo) or pUnit.isHasPromotion(iPromo2):
										if pUnit.plot().isCity() or pUnit.plot().getImprovementType() in L.LImprFortShort:
												pUnit.getGroup().pushMission(MissionTypes.MISSION_FORTIFY, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
												return True
										else:
												pUnit.setUnitAIType(UnitAITypes.UNITAI_ATTACK)
												pUnit.setHasPromotion(iPromo, False)
												pUnit.setHasPromotion(iPromo2, False)

								# Barbarische Emigranten stehen nur rum und benoetigen unnoetig Rechenzeit
								elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_EMIGRANT"):
										pUnit.kill(True, -1)
										return True
								# Barbarische befreite Sklaven stehen nur rum und benoetigen unnoetig Rechenzeit
								elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_FREED_SLAVE"):
										pUnit.kill(True, -1)
										return True
								# Barbarische Haendler sind unnoetig, ausser Handelskarren mit Auftrag (PAE 7.23)
								elif pUnit.getUnitType() in L.LTradeUnits:
										if PAE_Barbaren.doBarbTradeMove(pUnit):
												return True
										pUnit.kill(True, -1)
										return True
								# Barbarische Tiere sollen keine Stadt betreten / Barbarian animals will be disbanded when moving into a city
								elif pUnit.getUnitAIType() == UnitAITypes.UNITAI_ANIMAL:
										if pPlot.isCity() or pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_DARK_ICE"):
												pUnit.kill(True, -1)
												return True

								# ab hier mit BarbUnits raus aus der kompletten Funktion AI_unitUpdate
								return False
						# -------------------------------

						# Inquisitor
						if iUnitType in L.LInquisitors:
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("AI Inquisitor",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								if self.doInquisitorCore_AI(pUnit):
										return True

						# Freed slaves
						elif iUnitType == gc.getInfoTypeForString("UNIT_FREED_SLAVE"):
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("AI Freed Slave",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								if self._doSettleFreedSlaves_AI(pUnit):
										return True

						# UNITAI_MISSIONARY = 14
						elif pUnit.getUnitAIType() == 14:
								self.doAIMissionReligion(pUnit)

						# Elefanten (Mahuts): gefangene Elefanten in eigener Stadt ausbilden, Arbeits- -> Kriegselefant im Krieg
						elif iUnitType == gc.getInfoTypeForString("UNIT_ELEFANT") or pUnit.getUnitClassType() == gc.getInfoTypeForString("UNITCLASS_WORK_ELEPHANT"):
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_ELEFANTENZUCHT")):
										pCivInfo = gc.getCivilizationInfo(pOwner.getCivilizationType())
										iWork = pCivInfo.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_WORK_ELEPHANT"))
										iWar = pCivInfo.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_WAR_ELEPHANT"))
										bWar = pTeam.getAtWarCount(True) > 0
										# gefangener Elefant: in eigener Stadt fuer 50 Gold ausbilden (Krieg: Kriegselefant, Frieden: Arbeitselefant)
										if iUnitType == gc.getInfoTypeForString("UNIT_ELEFANT"):
												if pPlot.isCity() and pPlot.getOwner() == iOwner:
														if pOwner.getGold() >= 50:
																iNewUnit = iWork
																if bWar and iWar != -1 or iWork == -1:
																		iNewUnit = iWar
																if iNewUnit != -1:
																		pOwner.changeGold(-50)
																		pNewUnit = PAE_Unit.doUpgradeVeteran(pUnit, iNewUnit, False)
																		if pNewUnit is not None:
																				pNewUnit.finishMoves()
																		return True
												else:
														pCity = PAE_Unit.getNearestCity(pUnit)
														if pCity is not None and not pCity.isNone():
																pUnit.getGroup().pushMoveToMission(pCity.getX(), pCity.getY())
																return True
										# Arbeitselefant: im Krieg im eigenen Land gelegentlich zum Kriegselefanten umruesten
										elif bWar and iWar != -1 and pPlot.getOwner() == iOwner:
												if CvUtil.myRandom(4, "AI_WorkElephant2War") == 1:
														pNewUnit = PAE_Unit.doUpgradeVeteran(pUnit, iWar, False)
														if pNewUnit is not None:
																pNewUnit.finishMoves()
														return True
								# sonst: DLL-KI (Bau beschleunigen) statt herumwandern wie ein Wildtier
								if iUnitType == gc.getInfoTypeForString("UNIT_ELEFANT") and pUnit.getUnitAIType() == UnitAITypes.UNITAI_ANIMAL:
										pUnit.setUnitAIType(UnitAITypes.UNITAI_ENGINEER)

						# Kamel (Zucht/Kamellager)
						elif iUnitType == gc.getInfoTypeForString("UNIT_CAMEL"):
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("AI Camel",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_KAMELZUCHT")):
										if self.doSpreadStrategicBonus_AI(pUnit, gc.getInfoTypeForString("BUILDING_CAMEL_STABLE"), gc.getInfoTypeForString("BONUS_CAMEL")):
												return True

						# Great Prophet makes Capital to Holy City (769)
						elif iUnitType == gc.getInfoTypeForString("UNIT_PROPHET"):
								pCapital = pOwner.getCapitalCity()
								iReligions = gc.getNumReligionInfos()
								for iReligion in range(iReligions):
										if iReligion in L.LRelisRemapCapital:
												if gc.getGame().isReligionFounded(iReligion):
														pHolyCity = gc.getGame().getHolyCity(iReligion)
														if not pHolyCity.isNone() and pHolyCity.getID() == pCapital.getID(): 
																continue
														else:
																# Es darf auch dann die Heilige Stadt gesetzt werden, wenn sie zB zerstört wurde
																if pCapital.isHasReligion(iReligion) and (pHolyCity.isNone() or pHolyCity.getOwner() == iOwner):
																		gc.getGame().setHolyCity(iReligion, pCapital, 0)
																		
																		for iPlayer in range(gc.getMAX_PLAYERS()):
																				if not gc.getPlayer(iPlayer).isNone() and gc.getPlayer(iPlayer).isHuman():
																						CyInterface().addMessage(iPlayer, True, 10,
																							CyTranslator().getText("TXT_KEY_MESSAGE_GREAT_PROPHET_HOLY_CITY", (pCapital.getName(),gc.getReligionInfo(iReligion).getDescription())),
																							"AS2D_WELOVEKING", 2, "Art/Interface/Buttons/Actions/button_action_holycity.dds", ColorTypes(13), pCapital.getX(), pCapital.getY(), True, True)
																		
																		pUnit.kill(True, -1)
																		return True

								# PAE 7.19.1: Terraforming (774) nur in einer Wuesten-/Tundrastadt (mind. 3 Felder), bearbeitete Felder zuerst
								iDesert = gc.getInfoTypeForString("TERRAIN_DESERT")
								iTundra = gc.getInfoTypeForString("TERRAIN_TUNDRA")
								if not pPlot.isCity() and pPlot.getOwner() == iOwner and pPlot.getTerrainType() in (iDesert, iTundra) and pPlot.getFeatureType() == -1 and pPlot.getBonusType(-1) == -1:
										if PAE_Unit.doTerraforming(pUnit):
												return True
								elif pPlot.isCity() and pPlot.getOwner() == iOwner:
										pCity = pPlot.getPlotCity()
										iAnz = 0
										pTarget = None
										for i in range(gc.getNUM_CITY_PLOTS()):
												pLoopPlot = pCity.getCityIndexPlot(i)
												if pLoopPlot is None or pLoopPlot.isNone() or pLoopPlot.isCity() or pLoopPlot.getOwner() != iOwner:
														continue
												if pLoopPlot.getTerrainType() in (iDesert, iTundra) and pLoopPlot.getFeatureType() == -1 and pLoopPlot.getBonusType(-1) == -1:
														iAnz += 1
														if pTarget is None or pLoopPlot.isBeingWorked() and not pTarget.isBeingWorked():
																pTarget = pLoopPlot
										if iAnz >= 3 and pUnit.generatePath(pTarget, 0, False, None):
												pUnit.getGroup().pushMoveToMission(pTarget.getX(), pTarget.getY())
												return True

						# Trade and cultivation (Boggy). First, try cultivation. If unsuccessfull, try trade.
						# if pUnit.getUnitAIType() ==
						# gc.getInfoTypeForString("UNITAI_MERCHANT") and iUnitType != gc.getInfoTypeForString("UNIT_MERCHANT"):
						if iUnitType in L.LCultivationUnits:
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "CultivationUnit: " + pOwner.getName(), None, 2, None, ColorTypes(5), 0, 0, False, False)
								if PAE_Cultivation.doCultivation_AI(pUnit):
										#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Python AI Cultivation",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
										return True

								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "CultivationUnit: False", None, 2, None, ColorTypes(5), 0, 0, False, False)
								# 7.19.2: Fuhrwerk ohne Bonus-Aufgabe: eines bleibt als Reserve, weitere beliefern eine Stadt mit Nahrung
								if iUnitType == gc.getInfoTypeForString("UNIT_SUPPLY_FOOD"):
										if self.doSupplyFood_AI(pUnit):
												return True
								if iUnitType != gc.getInfoTypeForString("UNIT_WORKBOAT") and not pUnit.plot().isCity():
										pCity = PAE_Unit.getNearestCity(pUnit)
										if pCity != None:
												pUnit.getGroup().pushMoveToMission(pCity.getX(), pCity.getY())
												return True
										pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
										return True

								if pOwner.getUnitClassCount(pUnit.getUnitClassType()) > 3:
										pOwner.changeGold(25)
										pUnit.kill(True, -1)
										return True


						if iUnitType in L.LTradeUnits:

								# Debug
								# if iOwner != 0: return True
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "TradeUnit: " + pOwner.getName() + u"(%d)" % pOwner.getGold(), None, 2, None, ColorTypes(5), 0, 0, False, False)

								if pOwner.getUnitClassCount(pUnit.getUnitClassType()) > PAE_Trade.getMaxTradeUnits():
										pOwner.changeGold(25)
										pUnit.kill(True, -1)
										return True

								# Handelsschiffe tauchen in Inlandsstädten auf
								# PAE 7.23: nur in einer Stadt, isCoastalLand ist auf jedem Meerfeld falsch, 26 Schiffe auf See in 6 Runden aufgeloest
								if pPlot.isCity() and pUnit.getDomainType() == DomainTypes.DOMAIN_SEA and not PAE_Trade.isShipPlot(pPlot):
										pOwner.changeGold(25)
										pUnit.kill(True, -1)
										return True

								bTradeRouteActive = int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0))
								if bTradeRouteActive:
										PAE_Trade.doAutomateMerchant(pUnit)
										if not pUnit.isDead():
												# PAE: Keine Bewegung/Mission ausgeloest -> Zuege verbrauchen, sonst ruft die DLL die Einheit bis zum Schleifenlimit erneut auf
												if pUnit.canMove() and pUnit.getGroup().getLengthMissionQueue() == 0:
														# PAE: Runden ohne Bewegung zaehlen, ab 3 loescht doAutomateMerchant die Route
														if int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0)):
																CvUtil.addScriptData(pUnit, "autS", CvUtil.getScriptData(pUnit, ["autS"], 0) + 1)
														pUnit.finishMoves()
												elif CvUtil.getScriptData(pUnit, ["autS"], 0):
														CvUtil.removeScriptData(pUnit, "autS")
										return True
								else:
										# PAE 7.19.1: Haendler ohne Route errichten zuerst einen Handelsposten (736) auf einer neuen Ressource in der Naehe
										if pUnit.getDomainType() == DomainTypes.DOMAIN_LAND:
												pTarget = PAE_Unit.getHandelspostenPlot_AI(iOwner, pPlot, pUnit)
												if pTarget is not None:
														if pUnit.atPlot(pTarget):
																PAE_Unit.doBuildHandelsposten(pUnit)
														else:
																pUnit.getGroup().pushMoveToMission(pTarget.getX(), pTarget.getY())
														return True
										if not PAE_Trade.doAssignTradeRoute_AI(pUnit):
												pOwner.changeGold(25)
												pUnit.kill(True, -1)
												return True


								if pUnit.getDamage() > 0:
										pUnit.getGroup().pushMission(MissionTypes.MISSION_HEAL, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								#pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								return False

						# 7.19.2: Fuhrwerk (Nahrung abliefern) jetzt in doSupplyFood_AI, nach der Bonusverbreitung

						# 7.19.1: Praetorianer / Cohortes Urbanae bauen im Frieden ein Latifundium auf einer passenden Ressource im Stadtradius
						# (wie beim Menschen: Einheit wird verbraucht, kostet Gold; KI behaelt 100 Gold Reserve)
						iBuildLati = gc.getInfoTypeForString("BUILD_LATIFUNDIUM")
						if gc.getUnitInfo(iUnitType).getBuilds(iBuildLati) and pTeam.isHasTech(gc.getInfoTypeForString("TECH_RESERVISTEN")):
								iLatiCost = gc.getBuildInfo(iBuildLati).getCost()
								if pTeam.getAtWarCount(True) == 0 and pOwner.getGold() >= iLatiCost + 100 and pUnit.getGroup().getNumUnits() == 1:
										eLati = gc.getBuildInfo(iBuildLati).getImprovement()
										pTarget = None
										iBestDist = -1
										for loopCity in CvUtil.getCities(pOwner):
												if loopCity.plot().getArea() != pPlot.getArea():
														continue
												for iI in range(gc.getNUM_CITY_PLOTS()):
														loopPlot = loopCity.getCityIndexPlot(iI)
														if loopPlot is None or loopPlot.isNone() or loopPlot.isCity() or loopPlot.getOwner() != iOwner:
																continue
														eBonus = loopPlot.getBonusType(pOwner.getTeam())
														if eBonus == -1:
																continue
														iImp = loopPlot.getImprovementType()
														if iImp != -1 and "LATIFUNDIUM" in gc.getImprovementInfo(iImp).getType():
																continue
														# die Ressource muss angeschlossen bleiben
														if not gc.getImprovementInfo(eLati).isImprovementBonusTrade(eBonus):
																continue
														if not loopPlot.canBuild(iBuildLati, iOwner, False):
																continue
														iDist = plotDistance(pUnit.getX(), pUnit.getY(), loopPlot.getX(), loopPlot.getY())
														if iBestDist == -1 or iDist < iBestDist:
																iBestDist = iDist
																pTarget = loopPlot

										if pTarget is not None:
												if pUnit.atPlot(pTarget):
														if pTarget.getFeatureType() != -1 and gc.getBuildInfo(iBuildLati).isFeatureRemove(pTarget.getFeatureType()):
																pTarget.setFeatureType(-1, 0)
														pTarget.setImprovementType(eLati)
														pOwner.changeGold(-iLatiCost)
														pUnit.kill(True, -1)
														return True
												pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pTarget.getX(), pTarget.getY(), 0, False, False, MissionAITypes.NO_MISSIONAI, pTarget, pUnit)
												# Zuege immer verbrauchen (auch ohne Weg), sonst ruft die DLL AI_update erneut auf
												pUnit.finishMoves()
												return True

						iCivType = pUnit.getCivilizationType()

						# PAE Veterans und Rank Unit Promo Features

						# Unit Rang Promo -------
						if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT4")):
								# LEGION zu Praetorians
								if iUnitType in L.LUnits4Praetorians:
										# 7.20: Praetorianer erst mit Berufssoldaten
										if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_GRENZHEER")) and pTeam.isHasTech(gc.getInfoTypeForString("TECH_BERUFSSOLDATEN")):
												if pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_PRAETORIAN")) == 0:
														if pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_LEGION_TRIBUN")):
																if (pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_LEGION_CENTURIO")) or 
																		pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_LEGION_CENTURIO2")) ):
																		if (pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_LEGION_OPTIO")) or
																				pOwner.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_LEGION_OPTIO2")) ):
																				iNewUnit = gc.getInfoTypeForString("UNIT_PRAETORIAN")
																				PAE_Unit.doUpgradeVeteran(pUnit, iNewUnit, True)
																				return True
						# KI: immer und kostenlos
						iNewUnit = PAE_Unit.canUpgradeUnit(pUnit)
						if iNewUnit != -1: # and CvUtil.getScriptData(pUnit, ["P", "t"]) == "RangPromoUp":
								if PAE_Unit.doUpgradeRang(iOwner, pUnit.getID()):
										return True

						# Legion Kastell
						# KI: mit Kosten, wegen Reserve erst ab 50 Gold
						# PAE 7.19.2: gleiche Bedingungen wie beim Menschen (PAE_Unit.canDoKastell: eigene Stadt mit Ausbildungslager/Militaerakademie, Legion bis Principales)
						# Romans/Etruscans only
						if iCivType == gc.getInfoTypeForString("CIVILIZATION_ROME") or iCivType == gc.getInfoTypeForString("CIVILIZATION_ETRUSCANS"):
								if pOwner.getGold() > 50 and PAE_Unit.canDoKastell(pUnit):
										PAE_Unit.doKastell(iOwner, pUnit.getID())
										return True

						# Terrain Promos - Ausbildner / Trainer (in City)
						lTrainerPromotions = [
								gc.getInfoTypeForString("PROMOTION_WOODSMAN5"),
								gc.getInfoTypeForString("PROMOTION_GUERILLA5"),
								gc.getInfoTypeForString("PROMOTION_JUNGLE5"),
								gc.getInfoTypeForString("PROMOTION_SUMPF5"),
								gc.getInfoTypeForString("PROMOTION_DESERT5"),
								gc.getInfoTypeForString("PROMOTION_CITY_RAIDER5"),
								gc.getInfoTypeForString("PROMOTION_CITY_GARRISON5"),
								gc.getInfoTypeForString("PROMOTION_PILLAGE5"),
								gc.getInfoTypeForString("PROMOTION_NAVIGATION4")
						]
						for iPromo in lTrainerPromotions:
								if pUnit.isHasPromotion(iPromo):
										if self._AI_SettleTrainer(pUnit):
												# wenn die Einheit per AISettleTrainer gekillt wurde, dann raus hier
												return True

						# BEGIN Unit -> Horse UPGRADE
						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HORSEBACK_RIDING_2")):
								if iUnitType in L.LUnitAuxiliar or iUnitType == gc.getInfoTypeForString("UNIT_FOEDERATI"):

										bSearchPlot = False

										if iUnitType in L.LUnitAuxiliar:
												iNewUnitType = gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE")
												bSearchPlot = True
										elif iUnitType == gc.getInfoTypeForString("UNIT_FOEDERATI"):
												if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HUFEISEN")):
														iNewUnitType = gc.getInfoTypeForString("UNIT_HEAVY_HORSEMAN")
														bSearchPlot = True

										# Pferd suchen
										if bSearchPlot:
												UnitHorse = gc.getInfoTypeForString("UNIT_HORSE")
												iRange = pPlot.getNumUnits()
												for i in range(iRange):
														pLoopUnit = pPlot.getUnit(i)
														if pLoopUnit.getUnitType() == UnitHorse and pLoopUnit.getOwner() == iOwner:
																# Create a new unit
																NewUnit = pOwner.initUnit(iNewUnitType, pUnit.getX(), pUnit.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
																PAE_Unit.initUnitFromUnit(pUnit, NewUnit)
																NewUnit.setDamage(pUnit.getDamage(), -1)
																NewUnit.changeMoves(90)
																# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pUnit.kill(True, -1)  # RAMK_CTD
																pLoopUnit.kill(False, -1)  # andere Einheit direkt toeten, siehe isSuicide im CombatResult
																return True
						# END Unit -> Horse UPGRADE

						# Gebildete Sklaven
						if iUnitType == gc.getInfoTypeForString("UNIT_SLAVE_EDUCATED"):
								if self._doEducatedSlave_AI(pUnit):
										return True

						# Slaves settle into city
						elif iUnitType == gc.getInfoTypeForString("UNIT_SLAVE"):
								if pPlot.isCity() and pPlot.getOwner() == iOwner:
										pCity = pPlot.getPlotCity()
										if not pCity.isNone() and pCity.getID() not in self.PAE_AI_Cities_Slaves:
												eSpecialistGlad = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
												eSpecialistHouse = gc.getInfoTypeForString("SPECIALIST_SLAVE")
												eSpecialistFood = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
												eSpecialistProd = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")
												iCityPop = pCity.getPopulation()
												iCityGlads = pCity.getFreeSpecialistCount(eSpecialistGlad)
												iCitySlaves = pCity.getFreeSpecialistCount(eSpecialistHouse)
												iCitySlavesFood = pCity.getFreeSpecialistCount(eSpecialistFood)
												iCitySlavesProd = pCity.getFreeSpecialistCount(eSpecialistProd)

												# Zuerst Sklavenmarkt bauen
												bSlaveMarket = False
												iBuilding1 = gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")
												iBuilding2 = gc.getInfoTypeForString("BUILDING_STADT")
												if pCity.isHasBuilding(iBuilding1):
														bSlaveMarket = True
												elif pCity.isHasBuilding(iBuilding2):
														pCity.setNumRealBuilding(iBuilding1, 1)
														# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1) # RAMK_CTD
														pUnit.kill(True, -1)
														return True

												# Weitere Cities auf Sklavenmarkt checken und Sklaven zuerst dort hinschicken
												if lCities is None: lCities = PyPlayer(iOwner).getCityList()
												if len(lCities) > len(self.PAE_AI_Cities_Slavemarket):
														if CvUtil.myRandom(10, "ai_sklavenmarkt") < 2:
																(loopCity, pIter) = pOwner.firstCity(False)
																while loopCity:
																		if loopCity.getID() not in self.PAE_AI_Cities_Slavemarket:
																				# PAE AI City Instance
																				self.PAE_AI_Cities_Slavemarket.append(loopCity.getID())
																				if not loopCity.isHasBuilding(iBuilding1):
																						if loopCity.isHasBuilding(iBuilding2):
																								pUnit.getGroup().pushMoveToMission(loopCity.getX(), loopCity.getY())
																								return True
																		(loopCity, pIter) = pOwner.nextCity(pIter, False)

												iCitySlavesAll = iCitySlaves + iCitySlavesFood + iCitySlavesProd

												## TEST ##
												#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("AI Slave",iCitySlavesAll)), None, 2, None, ColorTypes(10), 0, 0, False, False)

												bHasGladTech = False
												iNumGlads = 0
												if pTeam.isHasTech(gc.getInfoTypeForString("TECH_GLADIATOR")):
														bHasGladTech = True
														# Gladidatorenplatz reservieren fuer Glads aber nur ab Pop 6
														if iCityPop > 5:
																iNumGlads = 3

												# settle as slaves
												if pCity.happyLevel() > iCitySlavesAll:
														if iCitySlavesAll + iCityGlads + iNumGlads < iCityPop:
																if iCitySlavesFood == 0:
																		pCity.changeFreeSpecialistCount(eSpecialistFood, 1)
																elif iCitySlavesProd == 0:
																		pCity.changeFreeSpecialistCount(eSpecialistProd, 1)
																elif iCitySlavesFood < iCitySlavesProd or iCitySlavesFood < iCitySlaves:
																		pCity.changeFreeSpecialistCount(eSpecialistFood, 1)
																elif iCitySlavesProd < iCitySlavesFood or iCitySlavesProd < iCitySlaves:
																		pCity.changeFreeSpecialistCount(eSpecialistProd, 1)
																else:
																		pCity.changeFreeSpecialistCount(eSpecialistHouse, 1)

																# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pUnit.kill(True, -1)  # RAMK_CTD
																return True

														# settle as gladiators
														if bHasGladTech:
																if iCitySlavesAll + iCityGlads <= iCityPop:
																		pCity.changeFreeSpecialistCount(eSpecialistGlad, 1)
																		# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																		pUnit.kill(True, -1)  # RAMK_CTD
																		return True


												# Priority 1 - Brotmanufaktur
												# assign to bread manufactory
												iBuilding1 = gc.getInfoTypeForString('BUILDING_BROTMANUFAKTUR')
												if pCity.isHasBuilding(iBuilding1):
														iFood = pCity.getBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_FOOD)
														if iFood < 3:
																iFood += 1
																pCity.setBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_FOOD, iFood)
																# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pUnit.kill(True, -1)  # RAMK_CTD
																return True

												# Priority 2 - Manufaktur
												# assign to manufactory
												iBuilding1 = gc.getInfoTypeForString('BUILDING_CORP3')
												if pCity.isHasBuilding(iBuilding1):
														#iFood = pCity.getBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_FOOD)
														iProd = pCity.getBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_PRODUCTION)
														if iProd < 5:  # and iProd <= iFood:
																iProd += 1
																pCity.setBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_PRODUCTION, iProd)
																# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pUnit.kill(True, -1)  # RAMK_CTD
																return True
														# elif iFood < 5:
														#    iFood += 1
														#    pCity.setBuildingYieldChange(gc.getBuildingInfo(iBuilding1).getBuildingClassType(), YieldTypes.YIELD_FOOD, iFood)
														#    # pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
														#    pUnit.kill(True, -1)  # RAMK_CTD
														#    return True

												# Priority 3 - Bordell
												# assign to the house of pleasure (bordell/freudenhaus)
												if PAE_Sklaven.doSlave2Bordell(pCity, pUnit):
														return True

												# Priority 4 - Theater
												# assign to the theatre
												if PAE_Sklaven.doSlave2Theatre(pCity, pUnit):
														return True

												# Priority 5 - Palace
												# assign to the Palace  10%
												if CvUtil.myRandom(10, "assign_slave_palace") == 1:
														if PAE_Sklaven.doSlave2Palace(pCity, pUnit):
																return True

												# Priority 6 - Temples
												# assign to a temple 10%
												if CvUtil.myRandom(10, "assign_slave_temple") == 1:
														if PAE_Sklaven.doSlave2Temple(pCity, pUnit):
																return True

												# Priority 7 - Feuerwehr
												# assign to the fire station 10%
												if CvUtil.myRandom(10, "assign_slave_temple") == 1:
														if PAE_Sklaven.doSlave2Feuerwehr(pCity, pUnit):
																return True

												# Priority 8 - Sell slave 25%
												if bSlaveMarket:
														if CvUtil.myRandom(4, "ai_sell_slave") == 1:
																iGold = CvUtil.myRandom(31, "sell_slave") + 10
																pOwner.changeGold(iGold)
																gc.getPlayer(gc.getBARBARIAN_PLAYER()).changeGold(iGold)
																pUnit.kill(True, -1)
																return True

												# PAE AI City Instance
												self.PAE_AI_Cities_Slaves.append(pCity.getID())

												# Sklaven sicherheitshalber in die Hauptstadt schicken
												pCapital = pOwner.getCapitalCity()
												if pCapital.getID() != -1 and pPlot.getArea() == pCapital.area().getID():
														if pCapital is not None and not pCapital.isNone():
																if not pUnit.atPlot(pCapital.plot()):
																		pUnit.getGroup().pushMoveToMission(pCapital.getX(), pCapital.getY())
																		return True

								# end: if pPlot.isCity

								# Slave -> Villages (secondary)
								LImpUpgrade = []
								for i in L.LVillages:
										if pOwner.getImprovementCount(i) > 0:
												LImpUpgrade = L.LVillages
												break

								# Slave -> Latifundium (primary)
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_RESERVISTEN")):
										for i in L.LLatifundien:
												if pOwner.getImprovementCount(i) > 0:
														LImpUpgrade = L.LLatifundien
														break

								if LImpUpgrade:
										for i in xrange(CyMap().numPlots()):
												pLoopPlot = CyMap().sPlotByIndex(i)
												if pLoopPlot.getOwner() == iOwner:
														iImp = pLoopPlot.getImprovementType()
														if iImp in LImpUpgrade:
																if pLoopPlot.getUpgradeTimeLeft(iImp, iOwner) > 1:
																		if iImp in L.LVillages:
																				pLoopPlot.changeUpgradeProgress(10)
																		else:
																				PAE_Sklaven.doUpgradeLatifundium(pLoopPlot)
																		pUnit.kill(True, -1)
																		return True

						# Donkeys
						elif iUnitType == gc.getInfoTypeForString("UNIT_ESEL"):
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_FENCES")):
										if self.doSpreadStrategicBonus_AI(pUnit, -1, gc.getInfoTypeForString("BONUS_ESEL")):
												return True
										else:
												pUnit.setUnitAIType(UnitAITypes.UNITAI_ENGINEER)

						# Horses - create stables
						elif iUnitType == gc.getInfoTypeForString("UNIT_HORSE"):
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_PFERDEZUCHT")):

										if self.doSpreadStrategicBonus_AI(pUnit, gc.getInfoTypeForString("BUILDING_STABLE"), gc.getInfoTypeForString("BONUS_HORSE")):
												return True

										if pPlot.isCity() and pPlot.getOwner() == iOwner:

												# Pferd verkaufen
												if pUnit.getGroup().getLengthMissionQueue() == 0: # and pOwner.getUnitClassCount(pUnit.getUnitClassType()) > 2:
													pOwner.changeGold(30)
													pUnit.kill(True, -1)
													return True

										# auf zur naechsten Stadt
										else:
												pCity = PAE_Unit.getNearestCity(pUnit)
												if pCity != None:
														pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pCity.getX(), pCity.getY(), 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
														return True

						# Auswanderer / Emigrant
						elif iUnitType == gc.getInfoTypeForString("UNIT_EMIGRANT"):

								# Auswanderer sollen Gemeinden bauen
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_HEILKUNDE")):
										LImpUpgradePlot = None
										iDistance = 999
										for i in xrange(CyMap().numPlots()):
												pLoopPlot = CyMap().sPlotByIndex(i)
												if pLoopPlot.getOwner() == iOwner:
														iImp = pLoopPlot.getImprovementType()
														if iImp == gc.getInfoTypeForString("IMPROVEMENT_VILLAGE"):
														
																iDistanceCheck = CyMap().calculatePathDistance(pUnit.plot(), pLoopPlot)
																if iDistanceCheck != -1 and iDistanceCheck < iDistance:
																		iDistance = iDistanceCheck
																		LImpUpgradePlot = pLoopPlot

										if LImpUpgradePlot != None:
												if LImpUpgradePlot.getX() == pUnit.getX() and LImpUpgradePlot.getY() == pUnit.getY():
														LImpUpgradePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_TOWN"))
														pUnit.kill(True, -1)
														return True
												else:
														pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, LImpUpgradePlot.getX(), LImpUpgradePlot.getY(), 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)

								# zu schwachen Staedten
								if pPlot.isCity() and pPlot.getOwner() == iOwner:

										lCityX = None
										iCityPop = 0
										if lCities is None: lCities = PyPlayer(iOwner).getCityList()
										for lCity in lCities:
												iPop = lCity.getPopulation()
												if lCityX is None or iPop < iCityPop:
														iCityPop = iPop
														lCityX = lCity

										if lCityX:
												if not pUnit.atPlot(lCityX.plot()) and pUnit.generatePath(lCityX.plot(), 0, False, None):  # generatePath returns True, if a path was found.
														pUnit.getGroup().pushMoveToMission(lCityX.getX(), lCityX.getY())
												else:
														lCityX.changePopulation(1)
														# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
														pUnit.kill(True, -1)  # RAMK_CTD
												return True

						# Beutegold / Treasure / Goldkarren -> zur Hauptstadt oder zur naechst gelegenen Stadt (Insel)
						elif iUnitType == gc.getInfoTypeForString("UNIT_GOLDKARREN"):

								# 7.23 hier nur die Gutschrift, den Weg macht die DLL in CvUnitAI AI_treasureMove, bei Gefahr wartet der Karren in der Stadt
								if pPlot.isCity() and pPlot.getOwner() == iOwner:
														pCity = pPlot.getPlotCity()
														if pCity.isCapital() or pCity.isGovernmentCenter():
																iGold = 50 + CvUtil.myRandom(50, "ai_beutegold")  # KI Bonus (HI: 10 + x)
																pOwner.changeGold(iGold)
																# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																pUnit.kill(True, -1)  # RAMK_CTD
																return True
														else:
																# kein Landweg zu Hauptstadt oder Provinzhauptstadt
																if not PAE_Unit.getGovCenter(pUnit):
																		# 1:20, dass das Gold auch ohne Hauptstadt/Provinzhauptstadt in die Kassa kommt
																		if CvUtil.myRandom(20, "do_ai_beutegold") == 1:
																				iGold = 50 + CvUtil.myRandom(30, "ai_beutegold")  # KI Bonus dafür weniger als oben
																				pOwner.changeGold(iGold)
																				# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																				pUnit.kill(True, -1)  # RAMK_CTD
																				return True

								return False

						# Trojanisches Pferd
						elif iUnitType == gc.getInfoTypeForString("UNIT_TROJAN_HORSE"):
								# 1: wenn das pferd in der naehe einer feindlichen stadt ist und diese ueber 100% defense hat -> anwenden

								iX = pUnit.getX()
								iY = pUnit.getY()

								for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
										loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
										if loopPlot is not None and not loopPlot.isNone():
												if loopPlot.isCity():
														loopCity = loopPlot.getPlotCity()
														if loopCity.getOwner() != pUnit.getOwner():
																if gc.getTeam(gc.getPlayer(pUnit.getOwner()).getTeam()).isAtWar(gc.getPlayer(loopCity.getOwner()).getTeam()):
																		iDamage = loopCity.getDefenseModifier(0)
																		if iDamage > 100:
																				loopCity.changeDefenseDamage(iDamage)
																				# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
																				pUnit.kill(True, -1)  # RAMK_CTD
																				return True

						# Gladiator und Gladiatorenschule
						elif iUnitType == gc.getInfoTypeForString("UNIT_GLADIATOR") and not pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_MERCENARY")):
								# nur wenn die Einheit im eigenen Terrain ist (und nicht im Kriegsgebiet)
								if pPlot.getOwner() == iOwner:
										if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_KONZIL5")) and pTeam.isHasTech(gc.getInfoTypeForString("TECH_GLADIATOR2")):
												iBuilding1 = gc.getInfoTypeForString("BUILDING_STADT")
												iBuilding2 = gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")
												(loopCity, pIter) = pOwner.firstCity(False)
												while loopCity:
														if not loopCity.isNone():
																if loopCity.isHasBuilding(iBuilding1) and not loopCity.isHasBuilding(iBuilding2):
																		loopCity.setNumRealBuilding(iBuilding2, 1)
																		pUnit.kill(True, -1)
																		return True
														(loopCity, pIter) = pOwner.nextCity(pIter, False)
						# -----------------

						# Druide soll Sklaven opfern
						elif iUnitType == gc.getInfoTypeForString("UNIT_DRUIDE"):
								# Checken, ob es Einheiten ohne Moral gibt und ob sich ein Sklave auf dem Plot befindet
								bSlaves = False
								bMorale = False
								iUnitSlave = gc.getInfoTypeForString("UNIT_SLAVE")
								iPromo = gc.getInfoTypeForString("PROMOTION_MORALE")

								for iUnit in range(pPlot.getNumUnits()):
										loopUnit = pPlot.getUnit(iUnit)
										if loopUnit.getOwner() == iOwner:
												if loopUnit.getUnitType() == iUnitSlave:
														bSlaves = True
												if loopUnit.isMilitaryHappiness():
														if not loopUnit.isHasPromotion(iPromo):
																if pUnit.getID() != loopUnit.getID():
																		bMorale = True

										if bSlaves and bMorale:
												PAE_Unit.doMoralUnits(pUnit, 2)
												PAE_Unit.doKillSlaveFromPlot(pUnit)
												pUnit.finishMoves()
												return True

						# Pirate pillages villages
						# PAE 7.19.2: gleiche Suche wie 726 (Dorf ohne Einheiten)
						elif iUnitType in L.DCaptureFromPirate:
							if PAE_Unit.getPillageVillage(pUnit, False) is not None:
								if CvUtil.myRandom(10, "do_ai_pirate_pillage_village") < 4:
									argsList = (726, 1, 0, iOwner, pUnit.getID())
									PAE_Unit.onModNetMessage(argsList)
									return True

						# PAE 7.19.1: KI hat 1-2 Piraten in der Flotte (wie Aktion 722), Umwandlung nur unbeobachtet von Menschen
						elif iUnitType in L.DCaptureByPirate:
							if pTeam.isHasTech(gc.getInfoTypeForString("TECH_PIRACY")) and not pPlot.isCity() and pUnit.getGroup().getNumUnits() == 1 and not pUnit.hasCargo():
								iPirates = 0
								for iPirate in L.DCaptureFromPirate:
									iPirates += pOwner.getUnitClassCount(gc.getUnitInfo(iPirate).getUnitClassType())
								if iPirates < 2 and CvUtil.myRandom(10, "ai_go2pirate") == 1:
									bSeen = False
									for iTeam in range(gc.getMAX_CIV_TEAMS()):
										if gc.getTeam(iTeam).isHuman() and pPlot.isVisible(iTeam, False):
											bSeen = True
											break
									if not bSeen:
										PAE_Unit.convert(pUnit, L.DCaptureByPirate[iUnitType], pOwner)
										return True

						# PAE 7.19.1: Katapulte umruesten (wie Aktion 775), alle Katapulte der Gruppe
						# Im Krieg Feuerkatapult (TECH_TORSION3). Steinkatapult neben einer feindlichen Stadt, die die KI behalten will
						if pTeam.getAtWarCount(True) > 0:
								pGroup = pUnit.getGroup()
								lCatapults = []
								pAnchor = None
								for i in range(pGroup.getNumUnits()):
										loopUnit = pGroup.getUnitAt(i)
										if loopUnit.getUnitType() in L.LBuildCatapults and not loopUnit.hasMoved():
												lCatapults.append(loopUnit)
										elif pAnchor is None:
												pAnchor = loopUnit
								if lCatapults:
										iNewUnit = -1
										if pTeam.isHasTech(gc.getInfoTypeForString("TECH_TORSION3")):
												iNewUnit = gc.getInfoTypeForString("UNIT_FIRE_CATAPULT")
												bNoRaze = gc.getGame().isOption(gc.getInfoTypeForString("GAMEOPTION_NO_CITY_RAZING"))
												iCulturePercent = gc.getDefineINT("RAZING_CULTURAL_PERCENT_THRESHOLD")
												for i in range(-1, 2):
														for j in range(-1, 2):
																loopPlot = plotXY(pUnit.getX(), pUnit.getY(), i, j)
																if loopPlot.isNone() or not loopPlot.isCity() or not pTeam.isAtWar(loopPlot.getTeam()):
																		continue
																loopCity = loopPlot.getPlotCity()
																# Kleiner Raze-Wert: Kaff, schlechte Lage, weit weg vom eigenen Regierungssitz -> anzuenden
																iRaze = 0
																if not loopCity.isHolyCity() and loopCity.getNumWorldWonders() == 0:
																		iPop = loopCity.getPopulation()
																		if iPop < 4:
																				iRaze += (4 - iPop) * 20
																		iBonus = 0
																		for k in range(gc.getNUM_CITY_PLOTS()):
																				pCityPlot = loopCity.getCityIndexPlot(k)
																				if pCityPlot is not None and not pCityPlot.isNone() and pCityPlot.getBonusType(pOwner.getTeam()) != -1:
																						iBonus += 1
																		if iBonus < 2:
																				iRaze += 20
																		iGovDist = 999
																		(pGovCity, pIter) = pOwner.firstCity(False)
																		while pGovCity:
																				if pGovCity.isGovernmentCenter():
																						iGovDist = min(iGovDist, plotDistance(loopCity.getX(), loopCity.getY(), pGovCity.getX(), pGovCity.getY()))
																				(pGovCity, pIter) = pOwner.nextCity(pIter, False)
																		if iGovDist != 999 and iGovDist > 12:
																				iRaze += (iGovDist - 12) * 5
																# Stadt wird behalten -> nicht anzuenden
																if bNoRaze or loopCity.calculateTeamCulturePercent(pOwner.getTeam()) >= iCulturePercent or iRaze < 50:
																		iNewUnit = -1
										if iNewUnit == -1:
												iNewUnit = gc.getCivilizationInfo(pOwner.getCivilizationType()).getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_CATAPULT"))
										bHeadChanged = False
										for loopUnit in lCatapults:
												if iNewUnit != -1 and loopUnit.getUnitType() != iNewUnit:
														if loopUnit.getID() == pUnit.getID():
																bHeadChanged = True
														pNewUnit = PAE_Unit.doUpgradeVeteran(loopUnit, iNewUnit, False)
														if pNewUnit is not None:
																if pAnchor is None:
																		pAnchor = pNewUnit
																else:
																		pNewUnit.joinGroup(pAnchor.getGroup(), False, True)
										if bHeadChanged:
												return True

						# Promotions ------------------

						# Legend can become a Great General
						if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT6")):
								if not pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_LEADER")):
										if pPlot.getOwner() == iOwner:
												pNewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GREAT_GENERAL"), pUnit.plot(), pOwner)
												GG_Name = PAE_Unit.getGGName(pOwner)
												if GG_Name != "":
														pNewUnit.setName(GG_Name)
												lPromos = [
														gc.getInfoTypeForString("PROMOTION_COMBAT6"),
														gc.getInfoTypeForString("PROMOTION_COMBAT5"),
														gc.getInfoTypeForString("PROMOTION_COMBAT4"),
														gc.getInfoTypeForString("PROMOTION_COMBAT3"),
														gc.getInfoTypeForString("PROMOTION_COMBAT2"),
														gc.getInfoTypeForString("PROMOTION_HERO")
												]
												for iPromo in lPromos:
														if pUnit.isHasPromotion(iPromo):
																pUnit.setHasPromotion(iPromo, False)
												# Reduce XP
												pUnit.setExperience(pUnit.getExperience() / 2, -1)

												# if pUnit.getLevel() > 3:
												#  pUnit.setLevel(pUnit.getLevel() - 3)
												# else:
												#  pUnit.setLevel(1)
						# -----------------

						# Moral kann von Rhetorik Helden oder Leader vergeben werden
						iPromo = gc.getInfoTypeForString("PROMOTION_RHETORIK")
						if pUnit.isHasPromotion(iPromo):
								# nur phasenweise machen
								if CvUtil.myRandom(5, "AI_doChanceGiveMoralePromo") == 1:
										PAE_Unit.doMoralUnits(pUnit, 1)

						# Kaufbare Promotions ------------------

						# In einer Stadt
						if pPlot.isCity():
								pCity = pPlot.getPlotCity()

								# Kauf einer edlen Ruestung (Promotion)
								if pTeam.isHasTech(gc.getInfoTypeForString("TECH_ARMOR")):
										iPromo = gc.getInfoTypeForString("PROMOTION_EDLE_RUESTUNG")
										iPromoPrereq = gc.getInfoTypeForString("PROMOTION_COMBAT5")
										if not pUnit.isHasPromotion(iPromo) and pUnit.isHasPromotion(iPromoPrereq):
												if pUnit.getUnitCombatType() not in L.LCombatNoRuestung:
														# Removed 'is not None' check getUnitCombatType() never returns None
														if pUnit.getUnitType() not in L.LUnitNoRuestung:
																iBuilding = gc.getInfoTypeForString("BUILDING_FORGE_WEAPONS")
																bonus1 = gc.getInfoTypeForString("BONUS_OREICHALKOS")
																bonus2 = gc.getInfoTypeForString("BONUS_MESSING")
																if pCity.isHasBuilding(iBuilding) and (pCity.hasBonus(bonus1) or pCity.hasBonus(bonus2)):
																		iCost = gc.getUnitInfo(pUnit.getUnitType()).getCombat() * 12
																		if iCost <= 0:
																				iCost = 180
																		if pOwner.getGold() > iCost * 3:
																				# AI soll zu 25% die Ruestung kaufen
																				if CvUtil.myRandom(4, "ai_ruestung") == 1:
																						pOwner.changeGold(-iCost)
																						pUnit.setHasPromotion(iPromo, True)
																						pUnit.finishMoves()
																						return True

								# Schiffe
								if pUnit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_NAVAL"):
										# Kauf eines Wellen-Oils (Promotion)
										if pTeam.isHasTech(gc.getInfoTypeForString("TECH_KUESTE")):
												bonus1 = gc.getInfoTypeForString("BONUS_OLIVES")
												iPromo = gc.getInfoTypeForString("PROMOTION_OIL_ON_WATER")
												iPromo2 = gc.getInfoTypeForString("PROMOTION_COMBAT2")

												if not pUnit.isHasPromotion(iPromo) and pUnit.isHasPromotion(iPromo2) and pCity.hasBonus(bonus1):
														iCost = int(PyInfo.UnitInfo(pUnit.getUnitType()).getProductionCost() / 2)
														if iCost <= 0:
																iCost = 80
														if pOwner.getGold() > iCost:
																pOwner.changeGold(-iCost)
																pUnit.setHasPromotion(iPromo, True)
																pUnit.finishMoves()
																return True
										# Mit Magnetkompass ausrüsten (Promotion)
										if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MAGNETISM")):
												bonus1 = gc.getInfoTypeForString("BONUS_MAGNETIT")
												iPromo = gc.getInfoTypeForString("PROMOTION_KOMPASS")

												if not pUnit.isHasPromotion(iPromo) and pCity.hasBonus(bonus1):
														iCost = 20
														if pOwner.getGold() > iCost:
																pOwner.changeGold(-iCost)
																pUnit.setHasPromotion(iPromo, True)
																pUnit.finishMoves()
																return True
										# Schiff reparieren
										if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_WERFT")):
												iCost = pUnit.getDamage()
												if pOwner.getGold() > iCost + 200:
														if CvUtil.myRandom(2, "AI_Ship_Repair") == 1:
																pOwner.changeGold(-iCost)
																pUnit.setDamage(0, -1)
																pUnit.finishMoves()
																return True

										# Crew austauschen
										if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_ANGST_SEA")):
											if gc.getTeam(pOwner.getTeam()).getAtWarCount(True):
												if CvUtil.myRandom(5, "AI_Ship_Change_Crew") == 1:
													iRange = gc.getNumPromotionInfos()
													for j in range(iRange):
														if "_FORM_" in gc.getPromotionInfo(j).getType():
															continue
														if pUnit.isHasPromotion(j):
															pUnit.setHasPromotion(j, False)
													if pOwner.hasTrait(gc.getInfoTypeForString("TRAIT_AGGRESSIVE")):
														pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_TRAIT_AGGRESSIVE"), True)
													pUnit.setLevel(0)
													iCost = pUnit.baseCombatStr() * 4 + pUnit.baseMoves() * 2 # cheaper for AI
													pOwner.changeGold(-iCost)
													pUnit.finishMoves()
													return True


								# Bless units (PAE V Patch 4)
								if pUnit.isMilitaryHappiness():
										iCost = 50  # 50% for HI
										if pOwner.getGold() > iCost:
												iPromo = gc.getInfoTypeForString("PROMOTION_BLESSED")
												if not pUnit.isHasPromotion(iPromo):
														#iBuilding1 = gc.getInfoTypeForString("BUILDING_CHRISTIAN_CATHEDRAL")
														iBuilding2 = gc.getInfoTypeForString("BUILDING_HAGIA_SOPHIA")
														if pCity.isHasBuilding(iBuilding2):
																pOwner.changeGold(-iCost)
																pUnit.setHasPromotion(iPromo, True)
																pUnit.finishMoves()
																return True

								# Escorte
								if iUnitType in L.LTradeUnits and pUnit.getDomainType() == DomainTypes.DOMAIN_LAND:
										# PAE 7.24 Zuweisung statt Vergleich, Kosten abziehen
										iPromo = gc.getInfoTypeForString("PROMOTION_SCHUTZ")
										if not pUnit.isHasPromotion(iPromo):
												iCost = 20
												if pOwner.isCivic(gc.getInfoTypeForString("CIVIC_SOELDNERTUM")):
														iCost = 15
												if pOwner.getGold() > iCost:
														pOwner.changeGold(-iCost)
														pUnit.setHasPromotion(iPromo, True)
														pUnit.finishMoves()
														return True

								# General oder Rhetoriker
								if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_RHETORIK")) or pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_LEADER")):
										if pCity.getOccupationTimer() > 0:
												pCity.setOccupationTimer(0)
										elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")):
												PAE_City.logCivilWar(pCity, 1, "beendet, Grund: General oder Rhetoriker in der Stadt")
												pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR"), 0)

						# in einer Stadt
						else:
								# ausserhalb einer Stadt

								# LEADER
								if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_LEADER")):
										# Wald niederbrennen
										if pPlot.getOwner() != -1:
												if pPlot.getFeatureType() in L.LForests:
														if gc.getTeam(gc.getPlayer(pPlot.getOwner()).getTeam()).isAtWar(pUnit.getTeam()):
																if CvUtil.myRandom(4, "AI_Leader_BurnDownTheForest") == 1:
																		PAE_Unit.doBurnDownForest(pUnit)
																		#return True

						# Governor / Statthalter (PAE 7.19.1)
						if pUnit.getUnitClassType() == gc.getInfoTypeForString("UNITCLASS_STATTHALTER"):
								if PAE_Unit.doStatthalterTurn_AI(pUnit):
										return True

				return False

		def AI_doWar(self, argsList):
				# eTeam = argsList[0]
				return False

		def AI_doDiplo(self, argsList):
				# ePlayer = argsList[0]
				return False

		def calculateScore(self, argsList):
				ePlayer = argsList[0]
				bFinal = argsList[1]
				bVictory = argsList[2]

				iPopulationScore = CvUtil.getScoreComponent(gc.getPlayer(ePlayer).getPopScore(), gc.getGame().getInitPopulation(
				), gc.getGame().getMaxPopulation(), gc.getDefineINT("SCORE_POPULATION_FACTOR"), True, bFinal, bVictory)
				iLandScore = CvUtil.getScoreComponent(gc.getPlayer(ePlayer).getLandScore(), gc.getGame().getInitLand(), gc.getGame().getMaxLand(), gc.getDefineINT("SCORE_LAND_FACTOR"), True, bFinal, bVictory)
				iTechScore = CvUtil.getScoreComponent(gc.getPlayer(ePlayer).getTechScore(), gc.getGame().getInitTech(), gc.getGame().getMaxTech(), gc.getDefineINT("SCORE_TECH_FACTOR"), True, bFinal, bVictory)
				iWondersScore = CvUtil.getScoreComponent(gc.getPlayer(ePlayer).getWondersScore(), gc.getGame().getInitWonders(),
																								 gc.getGame().getMaxWonders(), gc.getDefineINT("SCORE_WONDER_FACTOR"), False, bFinal, bVictory)
				return int(iPopulationScore + iLandScore + iWondersScore + iTechScore)

		def doHolyCity(self):
				# Reli-Gruendungsfehler rausfiltern
				iTech = gc.getInfoTypeForString("TECH_LIBERALISM")
				bTech = False
				iRange = gc.getMAX_PLAYERS()
				for i in range(iRange):
						pTeam = gc.getTeam(gc.getPlayer(i).getTeam())
						if pTeam.isHasTech(iTech):
								bTech = True
								break

				if not bTech:
						return True
				return False

		def doHolyCityTech(self, argsList):
				# eTeam = argsList[0]
				# ePlayer = argsList[1]
				# eTech = argsList[2]
				# bFirst = argsList[3]
				return False

		def doGold(self, argsList):
				# ePlayer = argsList[0]
				return False

		def doResearch(self, argsList):
				# ePlayer = argsList[0]
				return False

		def doGoody(self, argsList):
				# ePlayer = argsList[0]
				# pPlot = argsList[1]
				# pUnit = argsList[2]
				return False

		def doGrowth(self, argsList):
				# pCity = argsList[0]
				return False

		def doProduction(self, argsList):
				# pCity = argsList[0]
				return False

		def doCulture(self, argsList):
				# pCity = argsList[0]
				return False

		def doPlotCulture(self, argsList):
				# pCity = argsList[0]
				# bUpdate = argsList[1]
				# ePlayer = argsList[2]
				# iCultureRate = argsList[3]
				return False

		def doReligion(self, argsList):
				# pCity = argsList[0]
				return False

		def cannotSpreadReligion(self, argsList):
				iOwner, iUnitID, iReligion, iX, iY = argsList[0]
				return False

		def doGreatPeople(self, argsList):
				# pCity = argsList[0]
				return False

		def doMeltdown(self, argsList):
				# pCity = argsList[0]
				return False

		def doReviveActivePlayer(self, argsList):
				"allows you to perform an action after an AIAutoPlay"
				# iPlayer = argsList[0]
				return False

		def doPillageGold(self, argsList):
				"controls the gold result of pillaging"
				pPlot = argsList[0]
				pUnit = argsList[1]

				iPillageGold = 0
				iPillageGold = CvUtil.myRandom(gc.getImprovementInfo(pPlot.getImprovementType()).getPillageGold(), "ai_pillage_gold_1")
				iPillageGold += CvUtil.myRandom(gc.getImprovementInfo(pPlot.getImprovementType()).getPillageGold(), "ai_pillage_gold_2")

				iPillageGold += (pUnit.getPillageChange() * iPillageGold) / 100

				return iPillageGold

		def doCityCaptureGold(self, argsList):
				"controls the gold result of capturing a city"

				pOldCity = argsList[0]

				iCaptureGold = 0

				iCaptureGold += gc.getDefineINT("BASE_CAPTURE_GOLD")
				iCaptureGold += (pOldCity.getPopulation() * gc.getDefineINT("CAPTURE_GOLD_PER_POPULATION"))
				iCaptureGold += CvUtil.myRandom(gc.getDefineINT("CAPTURE_GOLD_RAND1"), "ai_capture_gold_1")
				iCaptureGold += CvUtil.myRandom(gc.getDefineINT("CAPTURE_GOLD_RAND2"), "ai_capture_gold_2")

				if gc.getDefineINT("CAPTURE_GOLD_MAX_TURNS") > 0:
						iCaptureGold *= min(max(gc.getGame().getGameTurn() - pOldCity.getGameTurnAcquired(), 0), gc.getDefineINT("CAPTURE_GOLD_MAX_TURNS"))
						iCaptureGold /= gc.getDefineINT("CAPTURE_GOLD_MAX_TURNS")

				return iCaptureGold

		def citiesDestroyFeatures(self, argsList):
				iX, iY = argsList
				return True

		def canFoundCitiesOnWater(self, argsList):
				iX, iY = argsList
				return False

		def doCombat(self, argsList):
				pSelectionGroup, pDestPlot = argsList
				return False

		def getConscriptUnitType(self, argsList):
				# iPlayer = argsList[0]
				iConscriptUnitType = -1  # return this with the value of the UNIT TYPE you want to be conscripted, -1 uses default system

				return iConscriptUnitType

		def getCityFoundValue(self, argsList):
				iPlayer, iPlotX, iPlotY = argsList
				iFoundValue = -1  # Any value besides -1 will be used

				return iFoundValue

		def canPickPlot(self, argsList):
				# pPlot = argsList[0]
				return True

		# 7.19.2 wird nicht mehr aufgerufen, gleiche Logik in der DLL
		def getUnitCostMod(self, argsList):
				iPlayer, iUnit = argsList
				iCostMod = -1  # Any value > 0 will be used

				if iPlayer != -1:
						pPlayer = gc.getPlayer(iPlayer)

						# Nomads (TEST)
						# if pPlayer.getCivilizationType() == gc.getInfoTypeForString("CIVILIZATION_HUNNEN"): return 0

						# Trait Aggressive: Einheiten 20% billiger / units 20% cheaper
						if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_AGGRESSIVE")) and gc.getUnitInfo(iUnit).isMilitaryHappiness():
								iCostMod = 80

				return iCostMod

		def getBuildingCostMod(self, argsList):
				iPlayer, iCityID, iBuilding = argsList
				pBuildingClass = gc.getBuildingClassInfo(gc.getBuildingInfo(iBuilding).getBuildingClassType())

				iCostMod = -1  # Any value > 0 will be used
				# Trait Builder/Bauherr: buildings 15% cheaper, wonders 25%
				if iPlayer != -1:
						pPlayer = gc.getPlayer(iPlayer)
						#pCity = pPlayer.getCity(iCityID)
						if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_INDUSTRIOUS")):
								if pBuildingClass.getMaxGlobalInstances() == -1 and pBuildingClass.getMaxTeamInstances() == -1 and pBuildingClass.getMaxPlayerInstances() == -1:
										iCostMod = 85
								else:
										iCostMod = 75
				# --
				# 7.19.2 Wunder wieder aufbauen kostet halb so viele Haemmer wie das Wunder
				if iBuilding == L.BUILDING_REPAIR_WONDER and iPlayer != -1:
						pCity = pPlayer.getCity(iCityID)
						if not pCity.isNone():
								lWonders = PAE_Disasters.getWonderRuins(pCity)
								iBase = pPlayer.getBuildingProductionNeeded(iBuilding)
								if lWonders and iBase > 0:
										iMod = PAE_Disasters.getWonderRepairCost(iPlayer, lWonders[0]) * 100 / iBase
										if iCostMod > 0:
												iMod = iMod * iCostMod / 100
										iCostMod = max(iMod, 2)
				return iCostMod

		def canUpgradeAnywhere(self, argsList):
				# pUnit = argsList

				bCanUpgradeAnywhere = 0

				return bCanUpgradeAnywhere

		def getWidgetHelp(self, argsList):
				eWidgetType, iData1, iData2, bOption = argsList
				
				# PB Mod
				if iData1 == 302016:
						return localText.getText("TXT_KEY_MOD_UNPAUSE_DESC", ())
				if iData1 == 47292:
						if iData2 == 1:
								return localText.getText("TXT_KEY_MOD_F9_DESELECT_OPPONENTS", ())
						if iData2 == 2:
								return localText.getText("TXT_KEY_MOD_F9_SELECT_ALL", ())
						if iData2 == 3:
								return localText.getText("TXT_KEY_MOD_F9_SELECT_BY_F4", ())

## ---------------------- ##
##   Platy WorldBuilder   ##
## ---------------------- ##
## Religion Screen ##
				if eWidgetType == WidgetTypes.WIDGET_HELP_RELIGION:
						if iData1 == -1:
								return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
## Mouse Over Civ Score List ##
				elif eWidgetType == WidgetTypes.WIDGET_CONTACT_CIV:
						pPlayer = gc.getPlayer(iData1)
						iTeam = pPlayer.getTeam()
						pTeam = gc.getTeam(iTeam)
						if pTeam.isHasTech(gc.getInfoTypeForString("TECH_CITY_STATE")):
								return CyTranslator().getText("[NEWLINE]", ()) + u" %c " % CyGame().getSymbolID(FontSymbols.DEFENSE_CHAR) + CyTranslator().getText("TXT_KEY_TECH_CITY_STATE", ()).upper()
## Platy WorldBuilder ##
				elif eWidgetType == WidgetTypes.WIDGET_PYTHON:
						if iData1 == 1027:
								return CyTranslator().getText("TXT_KEY_WB_PLOT_DATA", ())
						elif iData1 == 1028:
								return gc.getGameOptionInfo(iData2).getHelp()
						elif iData1 == 1029:
								if iData2 == 0:
										sText = CyTranslator().getText("TXT_KEY_WB_PYTHON", ())
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onFirstContact"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onChangeWar"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onVassalState"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCityAcquired"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCityBuilt"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCultureExpansion"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onGoldenAge"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onEndGoldenAge"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onGreatPersonBorn"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onPlayerChangeStateReligion"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onReligionFounded"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onReligionSpread"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onReligionRemove"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCorporationFounded"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCorporationSpread"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onCorporationRemove"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onUnitCreated"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onUnitLost"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onUnitPromoted"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onBuildingBuilt"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onProjectBuilt"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onTechAcquired"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onImprovementBuilt"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onImprovementDestroyed"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onRouteBuilt"
										sText += "\n" + CyTranslator().getText("[ICON_BULLET]", ()) + "onPlotRevealed"
										return sText
								elif iData2 == 1:
										return CyTranslator().getText("TXT_KEY_WB_PLAYER_DATA", ())
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_WB_TEAM_DATA", ())
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_TECH", ())
								elif iData2 == 4:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_PROJECT", ())
								elif iData2 == 5:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_UNIT", ()) + " + " + CyTranslator().getText("TXT_KEY_CONCEPT_CITIES", ())
								elif iData2 == 6:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_PROMOTION", ())
								elif iData2 == 7:
										return CyTranslator().getText("TXT_KEY_WB_CITY_DATA2", ())
								elif iData2 == 8:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_BUILDING", ())
								elif iData2 == 9:
										return "Platy Builder\nVersion: 4.10"
								elif iData2 == 10:
										return CyTranslator().getText("TXT_KEY_CONCEPT_EVENTS", ())
								elif iData2 == 11:
										return CyTranslator().getText("TXT_KEY_WB_RIVER_PLACEMENT", ())
								elif iData2 == 12:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_IMPROVEMENT", ())
								elif iData2 == 13:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_BONUS", ())
								elif iData2 == 14:
										return CyTranslator().getText("TXT_KEY_WB_PLOT_TYPE", ())
								elif iData2 == 15:
										return CyTranslator().getText("TXT_KEY_CONCEPT_TERRAIN", ())
								elif iData2 == 16:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_ROUTE", ())
								elif iData2 == 17:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_FEATURE", ())
								elif iData2 == 18:
										return CyTranslator().getText("TXT_KEY_MISSION_BUILD_CITY", ())
								elif iData2 == 19:
										return CyTranslator().getText("TXT_KEY_WB_ADD_BUILDINGS", ())
								elif iData2 == 20:
										return CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_RELIGION", ())
								elif iData2 == 21:
										return CyTranslator().getText("TXT_KEY_CONCEPT_CORPORATIONS", ())
								elif iData2 == 22:
										return CyTranslator().getText("TXT_KEY_ESPIONAGE_CULTURE", ())
								elif iData2 == 23:
										return CyTranslator().getText("TXT_KEY_PITBOSS_GAME_OPTIONS", ())
								elif iData2 == 24:
										return CyTranslator().getText("TXT_KEY_WB_SENSIBILITY", ())
								elif iData2 == 27:
										return CyTranslator().getText("TXT_KEY_WB_ADD_UNITS", ())
								elif iData2 == 28:
										return CyTranslator().getText("TXT_KEY_WB_TERRITORY", ())
								elif iData2 == 29:
										return CyTranslator().getText("TXT_KEY_WB_ERASE_ALL_PLOTS", ())
								elif iData2 == 30:
										return CyTranslator().getText("TXT_KEY_WB_REPEATABLE", ())
								elif iData2 == 31:
										return CyTranslator().getText("TXT_KEY_PEDIA_HIDE_INACTIVE", ())
								elif iData2 == 32:
										return CyTranslator().getText("TXT_KEY_WB_STARTING_PLOT", ())
								elif iData2 == 33:
										return CyTranslator().getText("TXT_KEY_INFO_SCREEN", ())
								elif iData2 == 34:
										return CyTranslator().getText("TXT_KEY_CONCEPT_TRADE", ())
								elif iData2 == 35:
										return CyTranslator().getText("TXT_KEY_WB_RIVER_FORD", ())
								elif iData2 == 36:
										return CyTranslator().getText("TXT_KEY_WB_RIVER_AUTOMATIC", ())
								elif iData2 == 37:
										return CyTranslator().getText("TXT_KEY_WB_RIVER_BRANCH", ())
								elif iData2 == 38:
										return CyTranslator().getText("TXT_KEY_WB_RIVER_COMPLETE", ())
						elif iData1 > 1029 and iData1 < 1040:
								if iData1 % 2:
										return "-"
								return "+"
						elif iData1 == 6782:
								return CyGameTextMgr().parseCorporationInfo(iData2, False)
						elif iData1 == 6785:
								return CyGameTextMgr().getProjectHelp(iData2, False, CyCity())
						elif iData1 == 6787:
								return gc.getProcessInfo(iData2).getDescription()
						elif iData1 == 6788:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
								return gc.getRouteInfo(iData2).getDescription()
## City Hover Text ##
						elif iData1 > 7199 and iData1 < 7300:
								iPlayer = iData1 - 7200
								pPlayer = gc.getPlayer(iPlayer)
								pCity = pPlayer.getCity(iData2)
								if CyGame().GetWorldBuilderMode():
										sText = "<font=3>"
										if pCity.isCapital():
												sText += CyTranslator().getText("[ICON_STAR]", ())
										elif pCity.isGovernmentCenter():
												sText += CyTranslator().getText("[ICON_SILVER_STAR]", ())
										sText += u"%s: %d<font=2>" % (pCity.getName(), pCity.getPopulation())
										sTemp = ""
										if pCity.isConnectedToCapital(iPlayer):
												sTemp += CyTranslator().getText("[ICON_TRADE]", ())
										for i in range(gc.getNumReligionInfos()):
												if pCity.isHolyCityByType(i):
														sTemp += u"%c" % (gc.getReligionInfo(i).getHolyCityChar())
												elif pCity.isHasReligion(i):
														sTemp += u"%c" % (gc.getReligionInfo(i).getChar())

										for i in range(gc.getNumCorporationInfos()):
												if pCity.isHeadquartersByType(i):
														sTemp += u"%c" % (gc.getCorporationInfo(i).getHeadquarterChar())
												elif pCity.isHasCorporation(i):
														sTemp += u"%c" % (gc.getCorporationInfo(i).getChar())
										if sTemp:
												sText += "\n" + sTemp

										iMaxDefense = pCity.getTotalDefense(False)
										if iMaxDefense > 0:
												sText += u"\n%s: " % (CyTranslator().getText("[ICON_DEFENSE]", ()))
												iCurrent = pCity.getDefenseModifier(False)
												if iCurrent != iMaxDefense:
														sText += u"%d/" % (iCurrent)
												sText += u"%d%%" % (iMaxDefense)

										sText += u"\n%s: %d/%d" % (CyTranslator().getText("[ICON_FOOD]", ()), pCity.getFood(), pCity.growthThreshold())
										iFoodGrowth = pCity.foodDifference(True)
										if iFoodGrowth != 0:
												sText += u" %+d" % (iFoodGrowth)

										if pCity.isProduction():
												sText += u"\n%s:" % (CyTranslator().getText("[ICON_PRODUCTION]", ()))
												if not pCity.isProductionProcess():
														sText += u" %d/%d" % (pCity.getProduction(), pCity.getProductionNeeded())
														iProduction = pCity.getCurrentProductionDifference(False, True)
														if iProduction != 0:
																sText += u" %+d" % (iProduction)
												sText += u" (%s)" % (pCity.getProductionName())

										iGPRate = pCity.getGreatPeopleRate()
										iProgress = pCity.getGreatPeopleProgress()
										if iGPRate > 0 or iProgress > 0:
												sText += u"\n%s: %d/%d %+d" % (CyTranslator().getText("[ICON_GREATPEOPLE]", ()), iProgress, pPlayer.greatPeopleThreshold(False), iGPRate)

										sText += u"\n%s: %d/%d (%s)" % (CyTranslator().getText("[ICON_CULTURE]", ()), pCity.getCulture(iPlayer),
																										pCity.getCultureThreshold(), gc.getCultureLevelInfo(pCity.getCultureLevel()).getDescription())

										lTemp = []
										for i in range(CommerceTypes.NUM_COMMERCE_TYPES):
												iAmount = pCity.getCommerceRateTimes100(i)
												if iAmount <= 0:
														continue
												sTemp = u"%d.%02d%c" % (pCity.getCommerceRate(i), pCity.getCommerceRateTimes100(i) % 100, gc.getCommerceInfo(i).getChar())
												lTemp.append(sTemp)
										if lTemp:
												sText += "\n"
												sText += ', '.join([lT for lT in lTemp])

										iMaintenance = pCity.getMaintenanceTimes100()
										if iMaintenance != 0:
												sText += "\n" + CyTranslator().getText("[COLOR_WARNING_TEXT]", ()) + CyTranslator().getText("INTERFACE_CITY_MAINTENANCE", ()) + " </color>"
												sText += u"-%d.%02d%c" % (iMaintenance/100, iMaintenance % 100, gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar())

										lBuildings = []
										lWonders = []
										for i in range(gc.getNumBuildingInfos()):
												if pCity.isHasBuilding(i):
														Info = gc.getBuildingInfo(i)
														if isLimitedWonderClass(Info.getBuildingClassType()):
																lWonders.append(Info.getDescription())
														else:
																lBuildings.append(Info.getDescription())
										if lBuildings:
												lBuildings.sort()
												sText += "\n" + CyTranslator().getText("[COLOR_BUILDING_TEXT]", ()) + CyTranslator().getText("TXT_KEY_PEDIA_CATEGORY_BUILDING", ()) + ": </color>"
												sText += ', '.join([lB for lB in lBuildings])

										if lWonders:
												lWonders.sort()
												sText += "\n" + CyTranslator().getText("[COLOR_SELECTED_TEXT]", ()) + CyTranslator().getText("TXT_KEY_CONCEPT_WONDERS", ()) + ": </color>"
												sText += ', '.join([lW for lW in lWonders])

										sText += "</font>"
										return sText
						## Religion Widget Text##
						elif iData1 == 7869:
								return CyGameTextMgr().parseReligionInfo(iData2, False)
						## Building Widget Text##
						elif iData1 == 7870:
								return CyGameTextMgr().getBuildingHelp(iData2, False, False, False, None)
						## Tech Widget Text##
						elif iData1 == 7871:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
								return CyGameTextMgr().getTechHelp(iData2, False, False, False, False, -1)
						## Civilization Widget Text##
						elif iData1 == 7872:
								iCiv = iData2 % 10000
								return CyGameTextMgr().parseCivInfos(iCiv, False)
						## Promotion Widget Text##
						elif iData1 == 7873:
								return CyGameTextMgr().getPromotionHelp(iData2, False)
						## Feature Widget Text##
						elif iData1 == 7874:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
								iFeature = iData2 % 10000
								return CyGameTextMgr().getFeatureHelp(iFeature, False)
						## Terrain Widget Text##
						elif iData1 == 7875:
								return CyGameTextMgr().getTerrainHelp(iData2, False)
						## Leader Widget Text##
						elif iData1 == 7876:
								iLeader = iData2 % 10000
								return CyGameTextMgr().parseLeaderTraits(iLeader, -1, False, False)
						## Improvement Widget Text##
						elif iData1 == 7877:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
								return CyGameTextMgr().getImprovementHelp(iData2, False)
						## Bonus Widget Text##
						elif iData1 == 7878:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())
								return CyGameTextMgr().getBonusHelp(iData2, False)
						## Specialist Widget Text##
						elif iData1 == 7879:
								return CyGameTextMgr().getSpecialistHelp(iData2, False)
						## Yield Text##
						elif iData1 == 7880:
								return gc.getYieldInfo(iData2).getDescription()
						## Commerce Text##
						elif iData1 == 7881:
								return gc.getCommerceInfo(iData2).getDescription()
						## PAE 7.23 Loyalitaet der Stadt, Balken im Stadtbildschirm ##
						elif iData1 == 7882:
								pCity = CyInterface().getHeadSelectedCity()
								if pCity is not None and not pCity.isNone():
										return PAE_City.getLoyaltyHelp(pCity)
								return u""
						## Corporation Screen ##
						elif iData1 == 8201:
								return CyGameTextMgr().parseCorporationInfo(iData2, False)
						## Military Screen ##
						elif iData1 == 8202:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_PEDIA_ALL_UNITS", ())
								return CyGameTextMgr().getUnitHelp(iData2, False, False, False, None)
						elif iData1 > 8299 and iData1 < 8400:
								iPlayer = iData1 - 8300
								pUnit = gc.getPlayer(iPlayer).getUnit(iData2)
								sText = CyGameTextMgr().getSpecificUnitHelp(pUnit, True, False)
								if CyGame().GetWorldBuilderMode():
										sText += "\n" + CyTranslator().getText("TXT_KEY_WB_UNIT", ()) + " ID: " + str(iData2)
										sText += "\n" + CyTranslator().getText("TXT_KEY_WB_GROUP", ()) + " ID: " + str(pUnit.getGroupID())
										sText += "\n" + "X: " + str(pUnit.getX()) + ", Y: " + str(pUnit.getY())
										sText += "\n" + CyTranslator().getText("TXT_KEY_WB_AREA_ID", ()) + ": " + str(pUnit.plot().getArea())
								return sText
						## Civics Screen ##
						elif iData1 == 8205 or iData1 == 8206:
								sText = CyGameTextMgr().parseCivicInfo(iData2, False, True, False)
								if gc.getCivicInfo(iData2).getUpkeep() > -1:
										sText += "\n" + gc.getUpkeepInfo(gc.getCivicInfo(iData2).getUpkeep()).getDescription()
								else:
										sText += "\n" + CyTranslator().getText("TXT_KEY_CIVICS_SCREEN_NO_UPKEEP", ())
								return sText
## River Feature Widget Text##
						elif iData1 == 8999:
								return CyTranslator().getText("TXT_KEY_WB_RIVER_DATA", ())
						elif iData1 in [9000, 9001]:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_CULTURELEVEL_NONE", ())

								# iFeatureRiver = CvUtil.findInfoTypeNum(
										# gc.getFeatureInfo,
										# gc.getNumFeatureInfos(),
										# 'FEATURE_RIVER')
								# return CyGameTextMgr().getFeatureHelp(iFeatureRiver, False)

								#if iData2 in [1000, 1001]:
								#		sText = CyTranslator().getText(CvRiverUtil.RiverKeymap["EMPTY"], ())
								#		if iData2 == 1001:
								#				sText += "\n" + CyTranslator().getText("TXT_KEY_WITH_RIVER_FORD", ())
								#		return sText
								#iRow = 0
								#for rtype in CvRiverUtil.RiverTypes:
								#		for align in CvRiverUtil.RiverTypes[rtype]:
								#				if iRow == iData2:
								#						sText = CyTranslator().getText(CvRiverUtil.RiverKeymap[rtype+"_"+align], ())
								#						if iData1 == 9001:
								#								sText += "\n" + CyTranslator().getText("TXT_KEY_WITH_RIVER_FORD", ())
								#						return sText
								#				iRow += 1
						elif iData1 in [9010, 9020, 9030, 9040, 9050, 9060, 9070]:
								return " "  # Returning of empty string would be problematic..
## ---------------------- ##
## Platy WorldBuilder End ##
## ---------------------- ##

				# if (eWidgetType == WidgetTypes.WIDGET_ACTION):
						# #PAE TradeRoute Advisor
						# if iData1 == -1:
								# if iData2 == 1: return CyTranslator().getText("TXT_KEY_TRADE_ROUTE_ADVISOR_SCREEN",())
								# if iData2 == 2: return CyTranslator().getText("TXT_KEY_TRADE_ROUTE2_ADVISOR_SCREEN",())

				if eWidgetType == WidgetTypes.WIDGET_GENERAL:
						# PAE TradeRoute Advisor
						if iData1 == 10000:
								# PAE 7.24: ein Icon fuer alle Tabs, Name des Fensters
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_TRADE_ROUTE2_ADVISOR_SCREEN", ())
								if iData2 == 2:
										return CyTranslator().getText("TXT_KEY_TRADE_ROUTE2_ADVISOR_SCREEN", ())
								# 7.19.2 Klingelton zu Rundenbeginn
								if iData2 == 3:
										return CyTranslator().getText("TXT_KEY_PAE_END_TURN_SOUND", ())
								# 7.19.2 Naechstes Zufallslied
								if iData2 == 4:
										return CyTranslator().getText("TXT_KEY_PAE_NEXT_MUSIC", ())
								# PAE 7.23: Musik an/aus
								if iData2 == 5:
										import CvScreensInterface
										if CvScreensInterface.mainInterface.bMusicOff:
												return CyTranslator().getText("TXT_KEY_PAE_MUSIC_OFF", ())
										return CyTranslator().getText("TXT_KEY_PAE_MUSIC_ON", ())

						# Inquisitor
						elif iData1 == 665:
								return CyTranslator().getText("TXT_KEY_GODS_INQUISTOR_CLEANSE_MOUSE_OVER", ())
						# Horse down
						elif iData1 == 666:
								return CyTranslator().getText("TXT_KEY_BUTTON_HORSE_DOWN", ())
						# Horse up
						elif iData1 == 667:
								return CyTranslator().getText("TXT_KEY_BUTTON_HORSE_UP", ())
						# Sklave -> Bordell
						elif iData1 == 668:
								return CyTranslator().getText("TXT_KEY_BUTTON_BORDELL", ())
						# Sklave -> Gladiator
						elif iData1 == 669:
								return CyTranslator().getText("TXT_KEY_BUTTON_GLADIATOR", ())
						# Sklave -> Theater
						elif iData1 == 670:
								return CyTranslator().getText("TXT_KEY_BUTTON_THEATRE", ())

						# ID 671 PopUp Vassal01 und Vassal02

						# Auswanderer / Emigrant
						elif iData1 == 672:
								return CyTranslator().getText("TXT_KEY_BUTTON_EMIGRANT", ())
						# Stadt aufloesen / disband city
						elif iData1 == 673:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_DISBAND_CITY", ())
								# PAE 7.24 Grund nennen
								pHeadUnit = CyInterface().getHeadSelectedUnit()
								if pHeadUnit and pHeadUnit.plot().isCity() and pHeadUnit.plot().getPlotCity().isWonderRazeProtected():
										return CyTranslator().getText("TXT_KEY_GAMEOPTION_PAE_NO_WONDER_RAZING", ())
								return CyTranslator().getText("TXT_KEY_BUTTON_DISBAND_CITY2", ())

						# ID 674 vergeben durch Hunnen-PopUp (CvScreensInterface - popupHunsPayment)

						# ID 675 vergeben durch Revolten-PopUp (CvScreensInterface - popupRevoltPayment)

						# 676 Freie UNIT durch TECH
						elif iData1 == 676:
								# 1 = Kultisten
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_MESSAGE_TECH_UNIT_1", ())
								# 2 = Missionare (Religion)
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_MESSAGE_TECH_UNIT_2", ())
								# 3 = Siedler
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_MESSAGE_TECH_UNIT_3", ())

						# Goldkarren
						elif iData1 == 677:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_MESSAGE_GOLDKARREN", ())
								# 7.19.2 kein Regierungssitz
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_HELP_GOLDKARREN_NO_PALACE", ())
								else:
										return CyTranslator().getText("TXT_KEY_HELP_GOLDKARREN2GOVCENTER", ())

						# ID 678 vergeben durch Provinz-PopUp (CvScreensInterface - popupProvinzPayment)

						# Sklave -> Schule
						elif iData1 == 679:
								return CyTranslator().getText("TXT_KEY_BUTTON_SCHULE", ())

						# Sklave -> Manufaktur Nahrung
						elif iData1 == 680:
								return CyTranslator().getText("TXT_KEY_BUTTON_MANUFAKTUR_FOOD", ())

						# Sklave -> Manufaktur Produktion
						elif iData1 == 681:
								return CyTranslator().getText("TXT_KEY_BUTTON_MANUFAKTUR_PROD", ())

						# ID 682 PopUp Vassal03
						# ID 683 PopUp Vassal04
						# ID 684 PopUp Vassal05
						# ID 685 PopUp Vassal06
						# ID 686 PopUp Vassal07
						# ID 687 PopUp Vassal08
						# ID 688 PopUp Vassal09
						# ID 689 PopUp Vassal10
						# ID 690 PopUp Vassal11
						# ID 691 PopUp Vassal12

						# Sklave -> Palace
						elif iData1 == 692:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2PALACE", ())
						# Sklave -> Temple
						elif iData1 == 693:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2TEMPLE", ())
						# Sklave -> sell
						elif iData1 == 694:
								return CyTranslator().getText("TXT_KEY_BUTTON_SELL_SLAVE", ())
						# Unit -> sell
						elif iData1 == 695:
								return CyTranslator().getText("TXT_KEY_BUTTON_SELL_UNIT", (iData2,))
						# Slave -> Feuerwehr
						elif iData1 == 696:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2FEUERWEHR", ())
						# Trojanisches Pferd
						elif iData1 == 697:
								return CyTranslator().getText("TXT_KEY_BUTTON_TROJAN_HORSE", ())
						# 698 INFO RangPromoUp (gemeinsam mit 751)
						# Unit -> Edle Ruestung
						elif iData1 == 699:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_BUY_EDLE_RUESTUNG", (iData2,))
								elif iData2 == -1:
										return CyTranslator().getText("TXT_KEY_BUTTON_BUY_EDLE_RUESTUNG_3", (iData2,))
								return CyTranslator().getText("TXT_KEY_BUTTON_BUY_EDLE_RUESTUNG_2", (iData2,))
						# Pillage road
						elif iData1 == 700:
								return CyTranslator().getText("TXT_KEY_MESSAGE_PILLAGE_ROAD", ())
						# Unit -> Wellen-Oil
						elif iData1 == 701:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_BUY_WATER_OIL", (iData2,))
								elif iData2 == -1:
										return CyTranslator().getText("TXT_KEY_BUTTON_BUY_WATER_OIL_3", (iData2,))
								return CyTranslator().getText("TXT_KEY_BUTTON_BUY_WATER_OIL_2", (iData2,))

						# ID 702 PopUp VassalTech HI-Hegemon
						# ID 703 PopUp VassalTech HI-Vassal
						# ID 704 PopUp Religionsaustreibung

						# Veteran -> Unit Upgrade eg. Principes + Hastati -> Triarii
						elif iData1 == 705 and iData2 > -1:
								sText = CyTranslator().getText("TXT_KEY_HELP_VETERAN2ELITE", (PyInfo.UnitInfo(iData2).getDescription(), gc.getUnitCombatInfo(PyInfo.UnitInfo(iData2).getUnitCombatType()).getDescription(), gc.getUnitInfo(iData2).getCombat(), gc.getUnitInfo(iData2).getMoves(), gc.getUnitInfo(iData2).getExtraCost()))
								# PAE 7.19.2: Hauptstadtpflicht
								if iData2 in L.LCapitalPromoUpUnits:
										sText += CyTranslator().getText("[NEWLINE][ICON_BULLET]", ()) + CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP3", ())
								# PAE 7.19.2: fehlende Tech/Pferde
								pUnit = CyInterface().getHeadSelectedUnit()
								if pUnit is not None and not pUnit.isNone():
										sText += PAE_Unit.getPromoReqText(pUnit, iData2)
								return sText

						# ID 706 PopUp Renegade City (keep or raze)

						# PAE 7.24 Soeldner beauftragen beim Spion, iData2 = 1000 + Status
						elif iData1 == 707 and iData2 >= 1000:
								sText = CyTranslator().getText("TXT_KEY_HELP_MERCENARIES_SPY", (PAE_Mercenaries.SPY_COMMISSION_COST,))
								if iData2 > 1000:
										sText += CyTranslator().getText("[NEWLINE]", ()) + CyTranslator().getText("TXT_KEY_HELP_MERCENARIES_SPY_NO_" + str(iData2 - 1000), ())
								return sText

						# PopUp Hire/Assign Mercenaries (City Button)
						elif iData1 == 707:
								return CyTranslator().getText("TXT_KEY_HELP_MERCENARIES_CITYBUTTON", ())

						# ID 708-715 Hire/Assign Mercenaries
						elif iData1 == 709:
								return CyTranslator().getText("TXT_KEY_POPUP_MERCENARIES_ASSIGN", ())

						# ID 716-717 Torture of assigend mercenary

						# Unit Formations
						elif iData2 == 718:
								# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("718 GameUtils erreicht",)), None, 2, None, ColorTypes(10), 0, 0, False, False)
								return u"<color=155,255,255,0>%s</color>" % gc.getPromotionInfo(iData1).getDescription()

						# ID 719 Promo 1 Trainer Building (Forest 1, Hills 1, City Defense 1, City Attack 1,...)
						elif iData1 == 719:
								if iData2 > -1:
										try:
												return CyTranslator().getText("TXT_KEY_HELP_PROMO_BUILDING", (gc.getBuildingInfo(iData2).getDescription(), gc.getPromotionInfo(L.DBuildingPromo[iData2]).getDescription()))
										except KeyError:
												pass

						# Legendary Hero can become a Great General
						elif iData1 == 720:
								return CyTranslator().getText("TXT_KEY_HELP_LEGEND_HERO_TO_GENERAL", ())

						# INFO BUTTONS: Techs / Elefanten / Kamel / Hunter / Slave death rates / Supply / ...
						elif iData1 == 721:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_HELP_ELEFANTENSTALL1", ())
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_HELP_ELEFANTENSTALL2", ())
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_HELP_ELEFANTENSTALL3", ())
								elif iData2 == 4:
										return CyTranslator().getText("TXT_KEY_HELP_KAMELSTALL1", ())
								elif iData2 == 5:
										return CyTranslator().getText("TXT_KEY_HELP_KAMELSTALL2", ())
								elif iData2 == 6:
										return CyTranslator().getText("TXT_KEY_HELP_KAMELSTALL3", ())
								elif iData2 == 7:
										return CyTranslator().getText("TXT_KEY_HELP_FEATURE_HUNTING", ())
								elif iData2 == 8:
										return CyTranslator().getText("TXT_KEY_HELP_UNIT_LEGION", ())
								elif iData2 == 9:
										return CyTranslator().getText("TXT_KEY_HELP_UNIT_PRAETORIAN", ())
								elif iData2 == 10:
										return CyTranslator().getText("TXT_KEY_HELP_UNIT_SUPPLY_WAGON", (PAE_Unit.getStackLimit(), PAE_Unit.getStackLimit()+20))
								elif iData2 == 11:
										return CyTranslator().getText("TXT_KEY_HELP_UNIT_SUPPLY_FOOD", (PAE_Unit.getUnitSupplyFood(),))
								elif iData2 == 12:
										return CyTranslator().getText("TXT_KEY_HELP_TRADE_UNITS", ())
								elif iData2 == 13:
										return CyTranslator().getText("TXT_KEY_HELP_UNIT_CAMP", ())
								elif iData2 == 14:
										return CyTranslator().getText("TXT_KEY_HELP_PFERDESTALL", ())
								elif iData2 == 15:
										return CyTranslator().getText("TXT_KEY_HELP_ELITE_MERCENARIES", ())
								elif iData2 == 16:
										return CyTranslator().getText("TXT_KEY_TECH_PATRONAT_HELP", ())
								elif iData2 == 17:
										return CyTranslator().getText("TXT_KEY_DYING_SLAVE_MINE_HELP", ())
								elif iData2 == 18:
										return CyTranslator().getText("TXT_KEY_DYING_SLAVE_FARM_HELP", ())
								elif iData2 == 19:
										return CyTranslator().getText("TXT_KEY_DYING_SLAVE_TECH_REDUCE_HELP", ())
								elif iData2 == 20:
										return CyTranslator().getText("TXT_KEY_HELP_ADD_ESEL", ())
								elif iData2 == 21:
										return CyTranslator().getText("TXT_KEY_HELP_TECH_VILLAGE2TOWN", ())
								elif iData2 == 22:
										return CyTranslator().getText("TXT_KEY_TECH_SKLAVENRECHTE_HELP", ())
								elif iData2 == 23:
										return CyTranslator().getText("TXT_KEY_TECH_KARTOGRAPHIE2_STRATEGY", ())

						# Piraten-Feature
						elif iData1 == 722:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_HELP_GO2PIRATE", ())
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_HELP_GO2PIRATE2", ())
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_HELP_GO2PIRATE4", ())

						# EspionageInfos (TechChooser)
						elif iData1 == 723:
								return gc.getEspionageMissionInfo(iData2).getText()
						# Veteran -> Reservist
						elif iData1 == 724:
								return CyTranslator().getText("TXT_KEY_SPECIALIST_RESERVIST_STRATEGY", ())
						# Reservist -> Veteran
						elif iData1 == 725:
								return CyTranslator().getText("TXT_KEY_HELP_RESERVIST_TO_VETERAN", ())
						# Pirate pillages villages
						elif iData1 == 726:
								return CyTranslator().getText("TXT_KEY_MISSION_PIRACY_COASTALVILLAGE", ())
						# iData2 = 1: UNIT_SUPPLY_FOOD: Nahrung abliefern
						# iData2 = 2: UNIT_SUPPLY_WAGON: Nahrung aufnehmen
						elif iData1 == 727:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_HELP_GETREIDE_ABLIEFERN", (PAE_Unit.getUnitSupplyFood(),))
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_HELP_GETREIDE_AUFNEHMEN", ())
						# Karte zeichnen
						elif iData1 == 728:
								return CyTranslator().getText("TXT_KEY_HELP_KARTE_ZEICHNEN", ())
						# Slave -> Library
						elif iData1 == 729:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2LIBRARY", ())
						# PAE 7.24 Slave -> Palace Library
						elif iData1 == 795:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2PALACELIBRARY", ())
						# Release slaves
						elif iData1 == 730:
								return CyTranslator().getText("TXT_KEY_BUTTON_RELEASESLAVES", ())
						# Send Missionary to a friendly city and spread its religion
						elif iData1 == 731:
								return CyTranslator().getText("TXT_KEY_BUTTON_SPREAD_RELIGION", ())
						# Send Trade Merchant into next foreign city
						# if (iData1 == 732):
						#  return CyTranslator().getText("TXT_KEY_MISSION_AUTOMATE_MERCHANT",())
						# Limes
						elif iData1 == 733:
								if iData2 == -1:
										return CyTranslator().getText("TXT_KEY_INFO_LIMES_0", ())
								elif iData2 == 0:
										return CyTranslator().getText("TXT_KEY_INFO_LIMES_1", ())
								return CyTranslator().getText("TXT_KEY_INFO_LIMES_2", ())
						# Sklave -> SPECIALIST_SLAVE_FOOD oder SPECIALIST_SLAVE_PROD
						elif iData1 == 734:
								if iData2 == 1:
										if bOption:
												return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2SPECIALIST1_TRUE", (iData2,))
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2SPECIALIST1_FALSE", (iData2,))
								elif iData2 == 2:
										if bOption:
												return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2SPECIALIST2_TRUE", (iData2,))
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2SPECIALIST2_FALSE", (iData2,))
						# Salae oder Dezimierung
						elif iData1 == 735:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_ACTION_SALAE_1", ())
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_1", ())
						# Handelsposten errichten
						elif iData1 == 736:
								return CyTranslator().getText("TXT_KEY_BUTTON_HANDELSPOSTEN", (gc.getBonusInfo(iData2).getDescription(),)) + u" %c" % (gc.getBonusInfo(iData2).getChar())
						# Provinzstatthalter / Tribut
						elif iData1 == 737:
								# PAE 7.24 Bischof statt Statthalter
								sKey = "TXT_KEY_BUTTON_CONTACT_STATTHALTER"
								pUnit = CyInterface().getHeadSelectedUnit()
								if pUnit and not pUnit.isNone() and pUnit.plot().isCity():
										sKey = PAE_City.getGovernorTextKey(pUnit.plot().getPlotCity(), sKey)
								return CyTranslator().getText(sKey, ())
						# Cultivation / Trade
						elif iData1 == 738:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_CULTIVATE_BONUS_FROM_CITY", ())
								return CyTranslator().getText("TXT_KEY_BUTTON_CULTIVATE_BONUS", ())
						elif iData1 == 739:
								if bOption:
										if iData2 == 1:
												return CyTranslator().getText("TXT_KEY_BUTTON_COLLECT_BONUS_CITY", ())
										elif iData2 == 2:
												return CyTranslator().getText("TXT_KEY_BUTTON_COLLECT_BONUS2", ())
										elif iData2 == 3:
												return CyTranslator().getText("TXT_KEY_BUTTON_COLLECT_BONUS3", ())
										else:
												return CyTranslator().getText("TXT_KEY_BUTTON_COLLECT_BONUS", ())
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_COLLECT_BONUS_IMPOSSIBLE", ())
						elif iData1 == 740:
								return CyTranslator().getText("TXT_KEY_BUTTON_BUY_BONUS", ())
						elif iData1 == 741:
								return CyTranslator().getText("TXT_KEY_BUTTON_SELL_BONUS", (iData2,))
						elif iData1 == 742:
								return CyTranslator().getText("TXT_KEY_SPREAD_IMPOSSIBLE_" + str(iData2), ())
						elif iData1 == 744:
								return CyTranslator().getText("TXT_KEY_CREATE_TRADE_ROUTE", ())
						elif iData1 == 748:
								return CyTranslator().getText("TXT_KEY_CANCEL_TRADE_ROUTE", ())
						# 7.22: Handelsrouten-Uebersicht, am Ziel aufwachen
						elif iData1 == 779:
								return CyTranslator().getText("TXT_KEY_TRADE_ROUTE_WAKE_HELP", ())
						elif iData1 == 780:
								return CyTranslator().getText("TXT_KEY_TRADE_ROUTE_HEAL_HELP", ())
						# PAE 7.24: Basisprofit und Praemie
						elif iData1 == 781:
								return CyTranslator().getText("TXT_KEY_TRADE_ADVISOR_PREMIUM_HELP", ())
						# -------------------------------------
						# Allgemeine Infos (aktionslose Buttons)
						elif iData1 == 749:
								# 1: no cults with civic Animism
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_INFO_CIVIC_NOCULT", ())
								# 2-4: Siegesstele/Siegestempel/Monument Infos
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_MONUMENT_INFO_1", ())
								elif iData2 == 3:
										return CyTranslator().getText("TXT_KEY_MONUMENT_INFO_2", ())
								elif iData2 == 4:
										return CyTranslator().getText("TXT_KEY_MONUMENT_INFO_3", ())
								# Dienstgrade Info im TechChooser
								elif iData2 == 5:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_GER", ())
								elif iData2 == 6:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_EGYPT", ())
								elif iData2 == 7:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_SUMER", ())
								elif iData2 == 8:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_ASSUR", ())
								elif iData2 == 9:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_SPARTA", ())
								elif iData2 == 10:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_MACEDON", ())
								elif iData2 == 11:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_PERSIA", ())
								elif iData2 == 12:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_GREEK", ())
								elif iData2 == 13:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_CARTH", ())
								elif iData2 == 14:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_ROM", ())
								elif iData2 == 15:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_ROM_EQUES", ())
								elif iData2 == 16:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_ROM_LATE", ())
								elif iData2 == 17:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_HUN", ())
								elif iData2 == 18:
										return CyTranslator().getText("TXT_KEY_RANK_START_INFO_PERSIA2", ())
								elif iData2 == 19:
										iBuild = gc.getInfoTypeForString("BUILD_ORE_CAMP")
										return CyTranslator().getText("TXT_KEY_TECH_OBSOLETES_NO_LINK", (gc.getBuildInfo(iBuild).getDescription(),))
								# Domestic Advisor Icon Info
								elif iData2 == 20:
										nl = CyTranslator().getText("[NEWLINE]", ())
										sText = u"%c " % CyGame().getSymbolID(FontSymbols.STAR_CHAR) + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_1", ())
										sText += nl + u"%c " % CyGame().getSymbolID(FontSymbols.SILVER_STAR_CHAR) + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_2", ())
										sText += nl + u"%c " % CyGame().getSymbolID(FontSymbols.OCCUPATION_CHAR) + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_3", ())
										sText += nl + u"%c " % CyGame().getSymbolID(FontSymbols.MAP_CHAR) + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_4", ())
										sText += nl + u"%c " % gc.getReligionInfo(gc.getInfoTypeForString("RELIGION_GREEK")).getChar() + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_5", ())
										sText += nl + u"%c " % gc.getReligionInfo(gc.getInfoTypeForString("RELIGION_NORDIC")).getChar() + CyTranslator().getText("TXT_KEY_INFO_DOMESTIC_ADVISOR_6", ())
										return sText
								# 7.21: Brandgefahr in der Stadtnamensleiste
								elif iData2 == 21:
										pCity = CyInterface().getHeadSelectedCity()
										if pCity is not None and not pCity.isNone():
												return PAE_City.getCityFireHelp(pCity)
										return u""


						# -------------------------------------
						# Unit Ethnic (MainInterface Unit Detail Promo Icons)
						elif iData1 == 750 and iData2 > -1:
								return gc.getCivilizationInfo(iData2).getAdjective(0)

						# Unit Rang Promo (INFO TEXT Military ranking)
						# 751 für die Ausführung in CvEventManager
						# 698 nur für die INFO (wird nicht im CvEventManager ausgeführt)
						elif iData1 == 751 or iData1 == 698:
								iPlayer = gc.getGame().getActivePlayer()
								# PAE 7.19.2: iData2 = Zieleinheit (vorher Unit-ID), die Einheit ist die ausgewaehlte
								iUnit = -1
								pUnit = CyInterface().getHeadSelectedUnit()
								if pUnit is not None and not pUnit.isNone():
										iUnit = pUnit.getUnitType()
								iNewUnit = iData2

								sText = u"<font=3>" + CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP", ()) + u"</font>"
								sText += u"<font=2>" + CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP2", ()) + u"</font>"
								if iNewUnit in L.LCapitalPromoUpUnits:
										sText += CyTranslator().getText("[NEWLINE][ICON_BULLET]", ()) + u"<font=3>" + CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP3", ()) + u"</font>"

								# PAE 7.19.2: ohne Einheit oder Ziel nur die Kopfzeilen
								if iUnit == -1 or iNewUnit == -1:
										return sText

								# PAE 7.19.2: fehlende Tech/Pferde
								sReq = PAE_Unit.getPromoReqText(pUnit, iNewUnit)
								if sReq:
										sText += u"<font=3>" + sReq + u"</font>"

								sText += u"<font=2>"
								if iUnit != -1 and iNewUnit != -1:
										sText += CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP4", (gc.getUnitInfo(iUnit).getDescription(),gc.getUnitInfo(iNewUnit).getDescription()))
										sText += CyTranslator().getText("  %d1[ICON_STRENGTH]", (gc.getUnitInfo(iNewUnit).getCombat(),))
										sText += CyTranslator().getText(" %d1[ICON_MOVES]", (gc.getUnitInfo(iNewUnit).getMoves(),))
										if gc.getUnitInfo(iNewUnit).getExtraCost() > 0:
												sText += CyTranslator().getText(" +%d1[ICON_GOLD]", (gc.getUnitInfo(iNewUnit).getExtraCost(),))
										iUnitCombatType = gc.getUnitInfo(iNewUnit).getUnitCombatType()
										sText += CyTranslator().getText("[NEWLINE][COLOR_UNIT_TEXT](%s1)[COLOR_REVERT][NEWLINE][NEWLINE]", (gc.getUnitCombatInfo(iUnitCombatType).getDescription(),))

								sText += CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP5", ())
								iDiff = gc.getUnitInfo(iNewUnit).getCombat() - gc.getUnitInfo(iUnit).getCombat()
								if iDiff > 0:
										sText += CyTranslator().getText(" +%d1[ICON_STRENGTH]", (iDiff,))
								iDiff = gc.getUnitInfo(iNewUnit).getMoves() - gc.getUnitInfo(iUnit).getMoves()
								if iDiff > 0:
										sText += CyTranslator().getText(" +%d1[ICON_MOVES]", (iDiff,))
								iDiff = gc.getUnitInfo(iNewUnit).getExtraCost() - gc.getUnitInfo(iUnit).getExtraCost()
								if iDiff > 0:
										sText += CyTranslator().getText(" +%d1[ICON_GOLD]", (iDiff,))
								iNewUnit2 = PAE_Unit.getUpgradeUnit(iPlayer, iNewUnit)
								if iNewUnit2 != -1:
										sText += CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP6", (gc.getUnitInfo(iNewUnit2).getDescription(),))
										sText += CyTranslator().getText("  %d1[ICON_STRENGTH]", (gc.getUnitInfo(iNewUnit2).getCombat(),))
										sText += CyTranslator().getText(" %d1[ICON_MOVES]", (gc.getUnitInfo(iNewUnit2).getMoves(),))
										if gc.getUnitInfo(iNewUnit2).getExtraCost() > 0:
												sText += CyTranslator().getText(" +%d1[ICON_GOLD]", (gc.getUnitInfo(iNewUnit2).getExtraCost(),))
										iUnitCombatType = gc.getUnitInfo(iNewUnit2).getUnitCombatType()
										sText += CyTranslator().getText("[NEWLINE][COLOR_HIGHLIGHT_TEXT](%s1)[COLOR_REVERT]", (gc.getUnitCombatInfo(iUnitCombatType).getDescription(),))
								sText += CyTranslator().getText("</font>[NEWLINE]", ())

								return sText

						# Bless units (Hagia Sophia, Great General)
						# Increase morale (Zeus)
						elif iData1 == 752:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_BUTTON_MORALE_UNIT", ())
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_BLESS_UNITS", ())
						# Slave -> Village, Latifundium, Emigrant -> Village/Town, Settler -> Village->Town
						elif iData1 == 753:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2LATIFUNDIUM", ())
								elif iData2 == 2:
										return CyTranslator().getText("TXT_KEY_BUTTON_VILLAGE2TOWN", ())
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE2VILLAGE", ())
						# Obsolete units (Tech Screen)
						elif iData1 == 754:
								if bOption:
										return CyTranslator().getText("TXT_KEY_TECH_OBSOLETES_NO_LINK", (gc.getUnitInfo(iData2).getDescription(),))
								else:
										return CyTranslator().getText("TXT_KEY_TECH_OBSOLETES_NO_LINK", (gc.getProjectInfo(iData2).getDescription(),))
						# Sklave -> Brotmanufaktur Nahrung
						elif iData1 == 755:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE_BROTMANUFAKTUR", ())
						# Rang Promo: Legion ins Ausbildungscamp: Increase Ranking of Legionaries
						elif iData1 == 756:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_LEGION2RANG", (gc.getUnitInfo(iData2).getDescription(),))
						# Statthalter ansiedeln
						elif iData1 == 757:
								if iData2 == 1:
										return CyTranslator().getText("TXT_KEY_BUTTON_SETTLE_STATTHALTER2", ())  # General or Hero
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_SETTLE_STATTHALTER", ())  # Statthalter
						# Heldendenkmal / Siegesdenkmal aufnehmen / bauen
						elif iData1 == 758:
								if iData2 == 0:
										return CyTranslator().getText("TXT_KEY_BUTTON_HELDENDENKMAL1", ())  # aufnehmen
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_HELDENDENKMAL2", (gc.getBuildingInfo(iData2).getDescription(),))  # bauen
						# Give morale to units
						elif iData1 == 759:
								if iData2 == 2:
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE_DRUIDE", ())
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_MORALE_UNITS", ())
						# Slaves on plot: head off -> gives morale
						elif iData1 == 760:
								return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE_HEAD", ())
						# Slaves on plot: fight against to gain XP
						elif iData1 == 761:
								if bOption:
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE_FIGHT4XP", ())
								else:
										return CyTranslator().getText("TXT_KEY_BUTTON_SLAVE_FIGHT4XP_INFO", ())
						# Escorte
						elif iData1 == 762:
								txt = CyTranslator().getText("TXT_KEY_HELP_UNIT_ESCORTE", (iData2,))
								txt += u" " + CyTranslator().getText("TXT_KEY_INFO_CIVIC_SOELDNERTUM_BONUS", ())
								return txt
						# Forts/Handelsposten erobern
						# elif iData1 == 763:
						#    return CyTranslator().getText("TXT_KEY_BUTTON_CAPTURE_FORT", ())
						# Vasallen entlassen bzw Städte geben
						elif iData1 == 764:
								return CyTranslator().getText("TXT_KEY_POPUP_VASALLEN_BUTTON", ())

						# General: Verbrannte Erde
						elif iData1 == 765:
								if iData2 == 0:
									return CyTranslator().getText("TXT_KEY_ACTION_BURN_FOREST", ())
								elif iData2 == 1:
									return CyTranslator().getText("TXT_KEY_ACTION_FOREST_RAM", ())
								elif iData2 == 2:
									return CyTranslator().getText("TXT_KEY_ACTION_VERBRANNTE_ERDE", ())

						# Pferdewechsel / Horse Swap
						elif iData1 == 766:
								if iData2 == 1:
									return CyTranslator().getText("TXT_KEY_ACTION_CAMEL_SWAP", ())
								else:
									return CyTranslator().getText("TXT_KEY_ACTION_HORSE_SWAP", ())

						# Magnetkompass
						elif iData1 == 767:
								return CyTranslator().getText("TXT_KEY_BUTTON_BUY_KOMPASS", ())

						# Schiff reparieren / Crew austauschen
						elif iData1 == 768:
							if bOption:
								return CyTranslator().getText("TXT_KEY_BUTTON_REPAIR_SHIP", (iData2,))
							else:
								return CyTranslator().getText("TXT_KEY_BUTTON_UNSET_PROMO_ANGST_SEA", ())

						# Great Prophet Holy City
						elif iData1 == 769:
								return CyTranslator().getText("TXT_KEY_BUTTON_GREAT_PROPHET_HOLY_CITY", ()) + u" %c" % (gc.getReligionInfo(iData2).getChar())

						# Statthalter: sell buildings
						elif iData1 == 770:
								return CyTranslator().getText("TXT_KEY_POPUP_STATTHALTER_SELL_0", ())

						# Hunter: Lager oder Beobachtungsturm
						elif iData1 == 771:
								# Lager
								if iData2 == 1:
										text = u"<color=155,255,255,0>%s</color> " % CyTranslator().getText("TXT_KEY_BUILD_CAMP", ())
										text += CyTranslator().getText("+1[ICON_FOOD]", ())
										if bOption:
												text += CyTranslator().getText(", +1[ICON_COMMERCE]", ())
										text += CyTranslator().getText("[NEWLINE]", ())
										text += CyTranslator().getText("TXT_KEY_ACTION_CHANCE_DISCOVER", ()) + u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_DEER")).getChar()
										text += CyTranslator().getText("[NEWLINE]", ())
										text += CyTranslator().getText("TXT_KEY_ACTION_CHANCE_DISCOVER", ()) + u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_FUR")).getChar()
										text += CyTranslator().getText("[NEWLINE]", ())
										text += CyTranslator().getText("TXT_KEY_BUILD_CAMP_HUNTER", ())
										return text
								# Beobachtungsturm
								elif iData2 == 2:
										# Dertuek
										text = CyTranslator().getText("[COLOR_HIGHLIGHT_TEXT]", ())
										text += CyTranslator().getText("TXT_KEY_BUILD_TURM", ())
										text += CyTranslator().getText("[COLOR_REVERT][NEWLINE]", ())
										text += CyTranslator().getText("TXT_KEY_BUILD_TURM_HELP", ())
										return text
								# Schürflager
								elif iData2 == 3:
										text = u"<color=155,255,255,0>%s</color> " % CyTranslator().getText("TXT_KEY_BUILD_ORE_CAMP", ())
										text += CyTranslator().getText("[NEWLINE][ICON_BULLET]+1[ICON_COMMERCE]", ())
										text += CyTranslator().getText("[NEWLINE]", ())
										text += CyTranslator().getText("TXT_KEY_BUILD_CAMP_HUNTER", ())
										return text
								# Pfad / Path
								elif iData2 == 4:
										return

						# Gladiator: Gladiatorenschule bauen
						elif iData1 == 772:
								return CyTranslator().getText("TXT_KEY_BUILD_GLADIATORENSCHULE", ())
						# Go to city
						elif iData1 == 773:
								return CyTranslator().getText("TXT_KEY_BUTTON_GO2CITY", ())
						# Terraforming
						elif iData1 == 774:
								return CyTranslator().getText("TXT_KEY_BUTTON_TERRAFORMING", ())
						# Katapulte/Catapults
						elif iData1 == 775:
								if iData2 == 1:
									return CyTranslator().getText("TXT_KEY_BUTTON_ACTION_CATAPULT_1", ())
								elif iData2 == 2:
									return CyTranslator().getText("TXT_KEY_BUTTON_ACTION_CATAPULT_2", ())
								else:
									return CyTranslator().getText("TXT_KEY_BUTTON_ACTION_CATAPULT_0", ())
						# Elefanten umwandeln
						elif iData1 == 776:
								pUnit = CyInterface().getHeadSelectedUnit()
								if pUnit is not None and pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ELEFANT"):
										return CyTranslator().getText("TXT_KEY_BUTTON_ELEFANT_TRAIN", (gc.getUnitInfo(iData2).getDescription(), 50))
								return CyTranslator().getText("TXT_KEY_BUTTON_ELEFANT_SWITCH", (gc.getUnitInfo(iData2).getDescription(),))


						# CITY_TAB replacements
						# PAE 7.24 Aussenberater Seite Krieg, Angreifer und Ziel in einer Zahl
						elif iData1 >= 500000 and iData1 < 600000:
								iAttacker = (iData1 - 500000) // 1000
								iTarget = (iData1 - 500000) % 1000
								pAttacker = gc.getPlayer(iAttacker)
								tradeData = TradeData()
								tradeData.ItemType = TradeableItems.TRADE_WAR
								tradeData.iData = gc.getPlayer(iTarget).getTeam()
								if gc.getTeam(pAttacker.getTeam()).isAtWar(tradeData.iData):
										return u""
								tNames = (pAttacker.getName(), gc.getPlayer(iTarget).getName())
								eDenial = pAttacker.getTradeDenial(CyGame().getActivePlayer(), tradeData)
								if eDenial == DenialTypes.NO_DENIAL:
										return CyTranslator().getText("TXT_KEY_FOREIGN_ADVISOR_WAR_JOIN_HELP", tNames)
								return CyTranslator().getText("TXT_KEY_FOREIGN_ADVISOR_WAR_REFUSE_HELP", tNames) + u"\n" + gc.getDenialInfo(int(eDenial)).getDescription()
						# PAE 7.24 Inlandsberater, Seite Gefahren: ganzer Revolte-Text
						elif iData1 == 88002:
								pCity = gc.getActivePlayer().getCity(iData2)
								if pCity and not pCity.isNone():
										return PAE_City.getRevoltStatus(pCity, False)[0]
								return u""
						elif iData1 == 88000:
								return gc.getCityTabInfo(iData2).getDescription()
						# PAE 7.22: Sortier-Symbole der Gebaeudeliste
						elif iData1 == 88001:
								import CvScreensInterface
								lChars = CvScreensInterface.mainInterface.getBuildingSortChars()
								return CyTranslator().getText("TXT_KEY_PAE_BUILDING_SORT", (u"%c" % lChars[iData2],))

				elif eWidgetType == WidgetTypes.WIDGET_HELP_PROMOTION:
						if iData2 == 718 and iData1 == -1:
								return u"<color=155,255,255,0>%s</color>" % CyTranslator().getText("TXT_KEY_PROMOTION_FORM_NONE", ())

				# Dertuek
				elif eWidgetType in (WidgetTypes.WIDGET_PEDIA_JUMP_TO_PROJECT, WidgetTypes.WIDGET_CREATE):
						sHelp = gc.getProjectInfo(iData1).getHelp()
						if sHelp:
								return u"\n" + sHelp

				# ***TEST***
				#CyInterface().addMessage(CyGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("X",iData1)), None, 2, None, ColorTypes(12), 0, 0, False, False)

				return u""

		# 7.19.2 wird nicht mehr aufgerufen, gleiche Logik in der DLL
		def getUpgradePriceOverride(self, argsList):
				iPlayer, iUnitID, iUnitTypeUpgrade = argsList

				pPlayer = gc.getPlayer(iPlayer)
				pUnit = pPlayer.getUnit(iUnitID)

				iPrice = gc.getDefineINT("BASE_UNIT_UPGRADE_COST")

				# PAE (for iCost -1 Units)
				iSub = pPlayer.getUnitProductionNeeded(pUnit.getUnitType())
				if iSub <= 1:
						iSub = pPlayer.getUnitProductionNeeded(iUnitTypeUpgrade) / 4 * 3

				iPrice += (max(0, (pPlayer.getUnitProductionNeeded(iUnitTypeUpgrade) - iSub)) * gc.getDefineINT("UNIT_UPGRADE_COST_PER_PRODUCTION"))

				if not pPlayer.isHuman() and not pPlayer.isBarbarian():
						pHandicapInfo = gc.getHandicapInfo(gc.getGame().getHandicapType())
						iPrice = iPrice * pHandicapInfo.getAIUnitUpgradePercent() / 100
						iPrice = iPrice * max(0, ((pHandicapInfo.getAIPerEraModifier() * pPlayer.getCurrentEra()) + 100)) / 100

				iPrice = iPrice * (100 - pUnit.getUpgradeDiscount()) / 100
				if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_ORGANIZED")):
						iPrice /= 2
				return max(0, iPrice)

		# AI: Strategische Bonusresourcenverbreitung
		# Pferd, Kamel, Ele, Hund / horse, camel, ele, dog

		def doSpreadStrategicBonus_AI(self, pUnit, eBuilding, eBonus):
				pUnitGroup = pUnit.getGroup()
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 0: missionType: " + str(pUnitGroup.getMissionType(0)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				# Mission 0: moveTo, -1: none
				if pUnitGroup.getMissionType(0) != 0:
						iOwner = pUnit.getOwner()
						pPlayer = gc.getPlayer(iOwner)

						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 1: " + pUnit.getName() + " iOwner: " + str(iOwner) + " PAE_AI_ID: " + str(self.PAE_AI_ID), None, 2, None, ColorTypes(10), 0, 0, False, False)

						# kultivieren wenn die Einheit auf dem korrekten Plot steht
						if CvUtil.getScriptData(pUnit, ["aiC"], 0):
								CvUtil.removeScriptData(pUnit, "aiC")
								if PAE_Cultivation._isBonusCultivationChance(iOwner, pUnit.plot(), eBonus, False, None):
										PAE_Cultivation.doCultivateBonus(pUnit.plot(), pUnit, eBonus, False)
										pUnit.kill(True, -1)
										return True

						# Nur 1x pro Runde alle Staedte checken
						# PAE AI Unit Instances (better turn time)
						tKey = (iOwner, gc.getGame().getGameTurn())
						if self.PAE_AI_ID != tKey:
								self.PAE_AI_ID = tKey

								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 2: iBonus: " + str(eBonus), None, 2, None, ColorTypes(10), 0, 0, False, False)
								#eCityStatus = gc.getInfoTypeForString("BUILDING_KOLONIE")
								iDistance = 99
								pCity = None
								lPlots = []

								(loopCity, pIter) = pPlayer.firstCity(False)
								while loopCity:
										# if loopCity.isHasBuilding(eCityStatus):
										if eBuilding == -1 or eBuilding > -1 and not loopCity.isHasBuilding(eBuilding):
												if pUnit.plot().getArea() == loopCity.plot().getArea():
														#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 3: CultivationCheck - " + loopCity.getName(), None, 2, None, ColorTypes(10), 0, 0, False, False)
														lPlotsCheck = PAE_Cultivation.getCityCultivatablePlots(loopCity, eBonus)
														if lPlotsCheck:
																iDistanceCheck = CyMap().calculatePathDistance(pUnit.plot(), loopCity.plot())
																if iDistanceCheck != -1 and iDistanceCheck < iDistance:
																		iDistance = iDistanceCheck
																		pCity = loopCity
																		lPlots = lPlotsCheck
																		break
										(loopCity, pIter) = pPlayer.nextCity(pIter, False)

								if pCity is not None and lPlots:
										iRand = CvUtil.myRandom(len(lPlots), "GameUtils_doSpreadStrategicBonus_AI")
										pPlot = lPlots[iRand]

										if pUnit.generatePath(pPlot, 0, False, None):
												if not pUnit.atPlot(pPlot):
														pUnitGroup.clearMissionQueue()
														CvUtil.addScriptData(pUnit, "aiC", 1)
														pUnit.getGroup().pushMoveToMission(pPlot.getX(), pPlot.getY())
														#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 4: moveTo" + pCity.getName() + u" " + str(pPlot.getX()) + u":" + str(pPlot.getY()), None, 2, None, ColorTypes(10), 0, 0, False, False)
												else:
														PAE_Cultivation.doCultivateBonus(pPlot, pUnit, eBonus, False)
														pUnit.kill(True, -1)
														#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Schritt 5: doCultivateBonus", None, 2, None, ColorTypes(10), 0, 0, False, False)
												return True
								
								## wenn keine Stadt gefunden wurde: Bonusgut mit dem meisten Bonusgut ersetzen
								## aber nur, wenn AI keins oder nur 1 davon besitzt
								## Bonus checken
								#iNum = pPlayer.countOwnedBonuses(eBonus)
								#if iNum < 2:
								#		iErsetzeBonus = -1
								#		for B in  L.LBonusStratCultivatable:
								#				if eBonus != B:
								#					iCheck = pPlayer.countOwnedBonuses(B)
								#					if iCheck > iNum:
								#							iNum = iCheck
								#							iErsetzeBonus = B
								#		# Stadt aussuchen
								#		if iErsetzeBonus != -1:
								#				(loopCity, pIter) = pPlayer.firstCity(False)
								#				while loopCity:
								#						if loopCity.isHasBuilding(eCityStatus):
								#							if not loopCity.isHasBuilding(eBuilding):
								#
								#								bOK = False
								#								lPlots = PAE_Cultivation.getCityCultivatedPlots(loopCity, iErsetzeBonus)
								#								if len(lPlots):
								#									for p in lPlots:
								#										if p.getBonusType(-1) == iErsetzeBonus:
								#											if PAE_Cultivation._bonusIsCultivatableFromCity(iOwner, loopCity, eBonus, False):
								#													p.setBonusType(-1)
								#													p.setImprovementType(-1)
								#													loopCity.setNumRealBuilding(eBuilding, 1)
								#													PAE_Cultivation.doBuildingCultivate(loopCity, eBuilding)
								#													pUnit.kill(True, -1)
								#													return True
								#
								#						(loopCity, pIter) = pPlayer.nextCity(pIter, False)
								
								# wenn gar nix geht, Unit verkaufen
								iRand = CvUtil.myRandom(10, "GameUtils_doSpreadStrategicBonus_AI_sellHorse")
								if iRand == 1:
										pPlayer.changeGold(25)
										pUnit.kill(True, -1)
										return True
				return False

		# Inquisitor -------------------
		def doInquisitorCore_AI(self, pUnit):
				iOwner = pUnit.getOwner()
				pOwner = gc.getPlayer(iOwner)
				iStateReligion = pOwner.getStateReligion()

				# CAN AI use inquisitor
				# PAE 7.24 canMove: der Inquisitor ueberlebt jetzt und darf nur einmal je Runde
				if iStateReligion >= 0 and pUnit.canMove() and pUnit.getGroup().getMissionType(0) != 0:
						#iTurn = gc.getGame().getGameTurn()
						#iOwnCulture = pOwner.getCultureHistory(iTurn)
						#lPlayers = PyGame().getCivPlayerList()
						lCities = PyPlayer(iOwner).getCityList()

						for pyCity in lCities:
								# has this city probably unhappiness of religion cause
								if pyCity.getAngryPopulation() > 0:
										lReligions = pyCity.getReligions()
										if len(lReligions) > 1:
												pCity = pOwner.getCity(pyCity.getID())
												for iReligion in lReligions:
														if iReligion != iStateReligion:
																if pCity.isHolyCityByType(iReligion) == 0:
																		# Makes the unit purge it
																		PAE_City.doInquisitorPersecution2(iOwner, pCity.getID(), -1, iReligion, pUnit.getID())
																		return True

		def getExperienceNeeded(self, argsList):
				# use this function to set how much experience a unit needs
				iLevel, iOwner = argsList

				iExperienceNeeded = 0

				# BTS: regular epic game experience
				# GlobalDefines: MIN_EXPERIENCE_PER_COMBAT, MAX_EXPERIENCE_PER_COMBAT: 1, 2
				# and PAE VI again
				# 2,5,10,17,26
				#iExperienceNeeded = iLevel * iLevel + 1

				# PAE IV: ab Lvl 7 mehr XP notwendig
				#if iLevel > 7: iExperienceNeeded += iLevel * 2

				# PAE V: L * (L+2) - (L / 2)
				# Min, Max: 1, 2
				# 2,7,13,22,32
				#iExperienceNeeded = iLevel * (iLevel+2) - iLevel/2
				
				# PAE 6.14: L * (L+2): 3,8,15,24,35
				# PAE 7.2: L * (L*3): 4,10,18,28,40
				iExperienceNeeded = iLevel * (iLevel+3)

				iModifier = gc.getPlayer(iOwner).getLevelExperienceModifier()
				if iModifier != 0:
						iExperienceNeeded += (iExperienceNeeded * iModifier + 99) / 100   # ROUND UP

				return iExperienceNeeded

		# Freed slaves for AI
		def _doSettleFreedSlaves_AI(self, pUnit):
				pUnitGroup = pUnit.getGroup()

				if pUnitGroup.getMissionType(0) != 0:
						iOwner = pUnit.getOwner()
						pOwner = gc.getPlayer(iOwner)

						pSeekCity = None
						iSeek = -1

						(loopCity, pIter) = pOwner.firstCity(False)
						while loopCity:
								iNum = loopCity.getYieldRate(1)
								if iSeek == -1 or iNum < iSeek:
										pSeekCity = loopCity
										iSeek = iNum
								(loopCity, pIter) = pOwner.nextCity(pIter, False)

						# PAE Better AI soll direkt ansiedeln
						if pSeekCity is not None and not pSeekCity.isNone():
								pSeekCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_CITIZEN2"), 1)  # wie Mensch (GreatPeoples im XML)
								# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
								pUnit.kill(True, -1)  # RAMK_CTD
								return True

		# 7.23 Gebildete Sklaven der KI: Schule oder Bibliothek, Privatschule errichten, ansiedeln, sonst verkaufen
		# Die DLL behandelt sie als Wissenschaftler und laesst sie ab der Klassik nur herumstehen
		def _doEducatedSlave_AI(self, pUnit):
				if pUnit.isCargo():
						return False

				iOwner = pUnit.getOwner()
				pOwner = gc.getPlayer(iOwner)
				pPlot = pUnit.plot()
				iX = pUnit.getX()
				iY = pUnit.getY()
				iMaxDist = 12  # Schulen nur in der Umgebung suchen, ansiedeln auf der ganzen Landmasse

				iSchool = gc.getInfoTypeForString("BUILDING_SCHULE")
				iLibrary = gc.getInfoTypeForString("BUILDING_LIBRARY")
				iSchoolClass = gc.getBuildingInfo(iSchool).getBuildingClassType()
				iLibraryClass = gc.getBuildingInfo(iLibrary).getBuildingClassType()
				# PAE 7.24 Palastbibliothek
				iPalaceLibrary = gc.getInfoTypeForString("BUILDING_LIBRARY3")
				iPalaceLibraryClass = gc.getBuildingInfo(iPalaceLibrary).getBuildingClassType()
				iSpecialist = gc.getInfoTypeForString("SPECIALIST_SLAVE_EDUCATED")
				lSlaves = [
						iSpecialist,
						gc.getInfoTypeForString("SPECIALIST_GLADIATOR"),
						gc.getInfoTypeForString("SPECIALIST_SLAVE"),
						gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD"),
						gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")
				]

				# Aufgaben: 0 Schule oder Bibliothek, 1 Privatschule errichten, 2 Palastbibliothek, 3 ansiedeln, 4 ansiedeln ohne Nahrungsueberschuss
				lTargets = []
				for loopCity in CvUtil.getCities(pOwner):
						loopPlot = loopCity.plot()
						if loopPlot.getArea() != pPlot.getArea():
								continue
						iDist = plotDistance(iX, iY, loopCity.getX(), loopCity.getY())
						iJob = -1
						if iDist <= iMaxDist:
								if loopCity.isHasBuilding(iSchool) and loopCity.getBuildingCommerceChange(iSchoolClass, CommerceTypes.COMMERCE_RESEARCH) < PAE_Sklaven.iMaxSchoolResearch:
										iJob = 0
								elif loopCity.isHasBuilding(iLibrary) and loopCity.getBuildingCommerceChange(iLibraryClass, CommerceTypes.COMMERCE_RESEARCH) < PAE_Sklaven.iMaxLibraryResearch:
										iJob = 0
								elif pUnit.canConstruct(loopPlot, iSchool):
										iJob = 1
								# PAE 7.24 nur +1 Forschung, darum nach Schule und Bibliothek
								elif loopCity.isHasBuilding(iPalaceLibrary) and loopCity.getBuildingCommerceChange(iPalaceLibraryClass, CommerceTypes.COMMERCE_RESEARCH) < PAE_Sklaven.iMaxPalaceLibraryResearch:
										iJob = 2
						# nicht foodDifference, das ist bei Unruhe und Siedlerbau hoechstens 0
						iFood = loopCity.getYieldRate(YieldTypes.YIELD_FOOD) - loopCity.foodConsumption(False, 0)
						if iJob == -1 and iFood >= 0:
								iSlaves = 0
								for iSpec in lSlaves:
										iSlaves += loopCity.getFreeSpecialistCount(iSpec)
								if iSlaves < loopCity.getPopulation():
										iJob = 3
										if iFood == 0:
												iJob = 4
						if iJob != -1:
								lTargets.append((iJob, iDist, loopCity.getID()))
				lTargets.sort()

				szLog = "%s/P%d SKLAVE gebildet" % (gc.getCivilizationInfo(pOwner.getCivilizationType()).getType().replace("CIVILIZATION_", ""), iOwner)

				for (iJob, iDist, iCity) in lTargets:
						pCity = pOwner.getCity(iCity)
						szCity = pCity.getName().encode("latin-1", "replace")

						# unterwegs
						if iDist > 0:
								if not pUnit.generatePath(pCity.plot(), 0, False, None):
										continue
								szReason = ("Platz in Schule oder Bibliothek", "Privatschule moeglich", "Platz in der Palastbibliothek", "Platz zum Ansiedeln", "Platz zum Ansiedeln")[iJob]
								gc.getGame().logAIDecision(1, "%s bei %d,%d geht nach %s, Grund: %s" % (szLog, iX, iY, szCity, szReason))
								pUnit.getGroup().pushMoveToMission(pCity.getX(), pCity.getY())
								# ohne Bewegung Zuege verbrauchen, sonst ruft die DLL die Einheit erneut auf
								if not pUnit.isDead() and pUnit.getX() == iX and pUnit.getY() == iY:
										pUnit.finishMoves()
								return True

						# am Ziel
						if iJob == 0:
								if PAE_Sklaven.doSlave2Schule(pCity, pUnit):
										gc.getGame().logAIDecision(1, "%s in %s: Schule, Grund: noch Platz" % (szLog, szCity))
										return True
								if PAE_Sklaven.doSlave2Library(pCity, pUnit):
										gc.getGame().logAIDecision(1, "%s in %s: Bibliothek, Grund: noch Platz" % (szLog, szCity))
										return True
						elif iJob == 1:
								pCity.setNumRealBuilding(iSchool, 1)
								gc.getGame().logAIDecision(1, "%s in %s: Privatschule errichtet, Grund: Stadt ohne Schule" % (szLog, szCity))
								pUnit.kill(True, -1)
								return True
						elif iJob == 2:
								if PAE_Sklaven.doSlave2PalaceLibrary(pCity, pUnit):
										gc.getGame().logAIDecision(1, "%s in %s: Palastbibliothek, Grund: noch Platz, Schulen und Bibliotheken voll" % (szLog, szCity))
										return True
						else:
								gc.getGame().logAIDecision(1, "%s in %s: angesiedelt, Grund: keine Schule frei, Nahrungsueberschuss %d" % (szLog, szCity, pCity.getYieldRate(YieldTypes.YIELD_FOOD) - pCity.foodConsumption(False, 0)))
								pCity.changeFreeSpecialistCount(iSpecialist, 1)
								pUnit.kill(True, -1)
								return True

				# nirgends Platz: verkaufen, Betrag wie beim Menschen
				iGold = CvUtil.myRandom(31, "sell_slave") + 10
				pOwner.changeGold(iGold)
				gc.getPlayer(gc.getBARBARIAN_PLAYER()).changeGold(iGold)
				gc.getGame().logAIDecision(1, "%s bei %d,%d fuer %d Gold verkauft, Grund: keine Stadt mit Platz erreichbar" % (szLog, iX, iY, iGold))
				pUnit.kill(True, -1)
				return True

		# Promotion Trainer Building (Forest 1, Hills 1, ...) -------------------
		def _AI_SettleTrainer(self, pUnit):
				iPlayer = pUnit.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				pPlot = pUnit.plot()

				# An necessary advantage for the AI: AI does not need to move unit into a city
				# An undone possibility: units gets some strong escort units to move to an own city
				if pPlot.getOwner() == iPlayer:
						lBuildings = []
						for iPromo in L.DPromosForPromoBuilding:
								if pUnit.isHasPromotion(iPromo):
										lBuildings.append((L.DPromosForPromoBuilding[iPromo], iPromo))

						for iBuilding, iPromo in lBuildings:
								(loopCity, pIter) = pPlayer.firstCity(False)
								while loopCity:
										if not loopCity.isHasBuilding(iBuilding):
												if iPromo != gc.getInfoTypeForString("PROMOTION_NAVIGATION4") or loopCity.isCoastal(gc.getMIN_WATER_SIZE_FOR_OCEAN()):
														loopCity.setNumRealBuilding(iBuilding, 1)
														# pUnit.doCommand(CommandTypes.COMMAND_DELETE, -1, -1)
														pUnit.kill(True, -1)  # RAMK_CTD
														return True
										(loopCity, pIter) = pPlayer.nextCity(pIter, False)
				return False

		# Religion des Missionars herausfinden
		# 7.19.2: Fuhrwerk (UNIT_SUPPLY_FOOD) der KI, das gerade kein Bonusgut verbreiten kann.
		# Das Fuhrwerk mit der kleinsten ID (ohne geladenes Bonusgut) bleibt als Reserve in einer Stadt.
		# Jedes weitere beliefert eine zufaellige andere eigene Stadt derselben Landmasse mit Nahrung,
		# Staedte ohne Nahrungsueberschuss werden bevorzugt. Das Ziel wird gemerkt (fx, fy).
		def doSupplyFood_AI(self, pUnit):
				iOwner = pUnit.getOwner()
				pOwner = gc.getPlayer(iOwner)
				pPlot = pUnit.plot()
				iUnitType = pUnit.getUnitType()
				
				iReserveID = -1
				(loopUnit, pIter) = pOwner.firstUnit(False)
				while loopUnit:
						if loopUnit.getUnitType() == iUnitType and not loopUnit.isDead() and int(CvUtil.getScriptData(loopUnit, ["b"], -1)) == -1:
								if iReserveID == -1 or loopUnit.getID() < iReserveID:
										iReserveID = loopUnit.getID()
						(loopUnit, pIter) = pOwner.nextUnit(pIter, False)
				
				if pUnit.getID() == iReserveID:
						if pPlot.isCity() and pPlot.getOwner() == iOwner:
								pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pPlot, pUnit)
								pUnit.finishMoves()
								return True
						pCity = PAE_Unit.getNearestCity(pUnit)
						if pCity is not None:
								pUnit.getGroup().pushMoveToMission(pCity.getX(), pCity.getY())
								if not pUnit.isDead():
										pUnit.finishMoves()
								return True
						return False
				
				# gemerktes Ziel noch gueltig?
				pTarget = None
				iX = int(CvUtil.getScriptData(pUnit, ["fx"], -1))
				iY = int(CvUtil.getScriptData(pUnit, ["fy"], -1))
				if iX != -1 and iY != -1:
						loopPlot = gc.getMap().plot(iX, iY)
						if loopPlot is not None and not loopPlot.isNone() and loopPlot.isCity() and loopPlot.getOwner() == iOwner:
								pTarget = loopPlot.getPlotCity()
				
				if pTarget is None:
						lAll = []
						lNeed = []
						for loopCity in CvUtil.getCities(pOwner):
								if loopCity.getX() == pUnit.getX() and loopCity.getY() == pUnit.getY():
										continue
								if loopCity.plot().getArea() != pPlot.getArea():
										continue
								if CyMap().calculatePathDistance(pPlot, loopCity.plot()) == -1:
										continue
								lAll.append(loopCity)
								if loopCity.foodDifference(True) <= 0:
										lNeed.append(loopCity)
						if lNeed:
								lAll = lNeed
						if lAll:
								pTarget = lAll[CvUtil.myRandom(len(lAll), "doSupplyFood_AI")]
								CvUtil.addScriptData(pUnit, "fx", pTarget.getX())
								CvUtil.addScriptData(pUnit, "fy", pTarget.getY())
						elif pPlot.isCity() and pPlot.getOwner() == iOwner:
								# keine andere Stadt erreichbar: hier abliefern
								pTarget = pPlot.getPlotCity()
						else:
								return False
				
				if pUnit.atPlot(pTarget.plot()):
						pTarget.changeFood(PAE_Unit.getUnitSupplyFood())
						pUnit.kill(True, -1)
						return True
				pUnit.getGroup().pushMoveToMission(pTarget.getX(), pTarget.getY())
				if not pUnit.isDead():
						pUnit.finishMoves()
				return True

		# 7.21: freie Heiler eines Spielers auf einem Feld (allein in ihrer Gruppe), ohne pExclude
		def getFreeHealers(self, pPlot, iOwner, pExclude=None):
				lHealers = []
				for k in range(pPlot.getNumUnits()):
						loopUnit = pPlot.getUnit(k)
						if loopUnit.getOwner() != iOwner or loopUnit.getUnitType() not in L.LUnitHealer:
								continue
						if pExclude is not None and loopUnit.getID() == pExclude.getID():
								continue
						if loopUnit.getGroup().getNumUnits() == 1:
								lHealers.append(loopUnit)
				return lHealers

		# 7.21: Heiler: einer je Grenzstadt, ueberzaehlige warten in einer Stadt auf einen Angriffsstack
		def doHealerCity_AI(self, pUnit, pPlot, pOwner):
				if pUnit.getGroup().getNumUnits() > 1:
						return False
				iOwner = pUnit.getOwner()
				lBorder = PAE_City.getBorderCities(iOwner)
				# in einer Grenzstadt ohne anderen Heiler mit kleinerer ID: bleiben
				if pPlot.isCity() and pPlot.getOwner() == iOwner and pPlot.getPlotCity().getID() in lBorder:
						bFirst = True
						for loopUnit in self.getFreeHealers(pPlot, iOwner, pUnit):
								if loopUnit.getID() < pUnit.getID():
										bFirst = False
										break
						if bFirst:
								pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pPlot, pUnit)
								pUnit.finishMoves()
								return True
				# naechste Grenzstadt ohne Heiler, sonst naechste eigene Stadt
				iX = pUnit.getX()
				iY = pUnit.getY()
				pTarget = None
				pNearest = None
				iBestDist = -1
				iNearDist = -1
				for loopCity in CvUtil.getCities(pOwner):
						if loopCity.plot().getArea() != pPlot.getArea():
								continue
						iDist = plotDistance(iX, iY, loopCity.getX(), loopCity.getY())
						if iNearDist == -1 or iDist < iNearDist:
								iNearDist = iDist
								pNearest = loopCity
						if loopCity.getID() in lBorder and not self.getFreeHealers(loopCity.plot(), iOwner, pUnit):
								if iBestDist == -1 or iDist < iBestDist:
										iBestDist = iDist
										pTarget = loopCity
				if pTarget is None:
						pTarget = pNearest
				if pTarget is None:
						return False
				if pUnit.atPlot(pTarget.plot()):
						pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pPlot, pUnit)
				else:
						pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pTarget.getX(), pTarget.getY(), 0, False, False, MissionAITypes.NO_MISSIONAI, pTarget.plot(), pUnit)
				if not pUnit.isDead():
						pUnit.finishMoves()
				return True

		# 7.21: Angriffsstack (Kopf, ab 4 Einheiten) ohne Heiler nimmt in der Stadt einen freien Versorgungskarren mit,
		# sonst einen Heiler, wenn danach noch einer in der Stadt bleibt
		def doAttackStackTakeHealer_AI(self, pUnit, pPlot):
				pGroup = pUnit.getGroup()
				# 7.23: Stapel von Stadtangreifern (Barbarenzug, Belagerung) schon ab 3 Einheiten und auch mit dem einzigen Heiler der Stadt
				bCityAttack = pUnit.getUnitAIType() == UnitAITypes.UNITAI_ATTACK_CITY
				iMinUnits = 4
				if bCityAttack:
						iMinUnits = 3
				if pGroup.getNumUnits() < iMinUnits:
						return
				if pUnit.getUnitAIType() not in (UnitAITypes.UNITAI_ATTACK_CITY, UnitAITypes.UNITAI_ATTACK, UnitAITypes.UNITAI_COLLATERAL):
						return
				iWagon = gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")
				for i in range(pGroup.getNumUnits()):
						loopUnit = pGroup.getUnitAt(i)
						if loopUnit.getUnitType() == iWagon or loopUnit.getUnitType() in L.LUnitHealer:
								return
				iOwner = pUnit.getOwner()
				pTake = None
				for k in range(pPlot.getNumUnits()):
						loopUnit = pPlot.getUnit(k)
						if loopUnit.getOwner() == iOwner and loopUnit.getUnitType() == iWagon and loopUnit.getGroup().getNumUnits() == 1 and not loopUnit.isCargo():
								pTake = loopUnit
								break
				if pTake is None:
						lHealers = self.getFreeHealers(pPlot, iOwner)
						if len(lHealers) > 1 or (bCityAttack and lHealers):
								pTake = lHealers[-1]
				if pTake is not None:
						pTake.joinGroup(pGroup, False, True)

		# 7.19.2: steht auf dem Feld ein anderer eigener Versorgungskarren, der keinem Stack angehoert?
		# bLowerID: nur Karren mit kleinerer ID zaehlen (so bleibt von mehreren in einer Stadt genau der erste)
		def hasOtherFreeSupplyWagon(self, pPlot, pUnit, bLowerID=False):
				for k in range(pPlot.getNumUnits()):
						loopUnit = pPlot.getUnit(k)
						if loopUnit.getOwner() == pUnit.getOwner() and loopUnit.getUnitType() == pUnit.getUnitType() and loopUnit.getID() != pUnit.getID():
								if bLowerID and loopUnit.getID() > pUnit.getID():
										continue
								if loopUnit.getGroup().getNumUnits() == 1:
										return True
				return False

		def getUnitReligion(self, iUnitType):
				if iUnitType == gc.getInfoTypeForString("UNIT_CELTIC_MISSIONARY"):
						return 0
				elif iUnitType == gc.getInfoTypeForString("UNIT_NORDIC_MISSIONARY"):
						return 1
				elif iUnitType == gc.getInfoTypeForString("UNIT_PHOEN_MISSIONARY"):
						return 2
				elif iUnitType == gc.getInfoTypeForString("UNIT_EGYPT_MISSIONARY"):
						return 3
				elif iUnitType == gc.getInfoTypeForString("UNIT_ROME_MISSIONARY"):
						return 4
				elif iUnitType == gc.getInfoTypeForString("UNIT_ZORO_MISSIONARY"):
						return 5
				elif iUnitType == gc.getInfoTypeForString("UNIT_GREEK_MISSIONARY"):
						return 6
				elif iUnitType == gc.getInfoTypeForString("UNIT_SUMER_MISSIONARY"):
						return 7
				elif iUnitType == gc.getInfoTypeForString("UNIT_HINDU_MISSIONARY"):
						return 8
				elif iUnitType == gc.getInfoTypeForString("UNIT_BUDDHIST_MISSIONARY"):
						return 9
				elif iUnitType == gc.getInfoTypeForString("UNIT_JEWISH_MISSIONARY"):
						return 10
				elif iUnitType == gc.getInfoTypeForString("UNIT_CHRISTIAN_MISSIONARY"):
						return 11
				#elif iUnitType == gc.getInfoTypeForString("UNIT_MISSIONARY_JAINISMUS"):
				#		return 12
				#elif iUnitType == gc.getInfoTypeForString("UNIT_ORTHODOX_MISSIONARY"):
				#		return 13
				elif iUnitType == gc.getInfoTypeForString("UNIT_ISLAMIC_MISSIONARY"):
						return 14
				return -1

		# Kult eines Kultisten herausfinden
		def getUnitKult(self, iUnitType):
				if iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_1"):
						return 0
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_2"):
						return 1
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_3"):
						return 2
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_4"):
						return 3
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_5"):
						return 4
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_6"):
						return 5
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_7"):
						return 6
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_8"):
						return 7
				elif iUnitType == gc.getInfoTypeForString("UNIT_EXECUTIVE_9"):
						return 8
				return -1

		# Missioniere automatisch nur Cities die ausserhalb des kontinentalen Bereichs sind
		def doAIMissionReligion(self, pUnit):
				if CvUtil.myRandom(10, "doAIMissionReligion") != 1:
						return

				iPlayer = pUnit.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				iReligion = self.getUnitReligion(pUnit.getUnitType())

				if iReligion == -1:
						return

				if pPlayer.getStateReligion() != iReligion:
						return

				(loopCity, pIter) = pPlayer.firstCity(False)
				while loopCity:
						if not loopCity.isNone():
								if not loopCity.isHasReligion(iReligion):

										# mission automatically
										if loopCity.plot().getArea() != pUnit.plot().getArea():
												loopCity.setHasReligion(iReligion, 1, 1, 0)
												return

						(loopCity, pIter) = pPlayer.nextCity(pIter, False)
				# Cities of vassals
				iPlayerTeam = pPlayer.getTeam()
				iRange = gc.getMAX_PLAYERS()
				for iVassal in range(iRange):
						pVassal = gc.getPlayer(iVassal)
						if pVassal.isAlive():
								iVassalTeam = pVassal.getTeam()
								pVassalTeam = gc.getTeam(iVassalTeam)
								if pVassalTeam.isVassal(iPlayerTeam):
										# PAE 7.19.2: Theokratie des Vasallen
										if pVassal.isNoNonStateReligionSpread() and pVassal.getStateReligion() != iReligion:
												continue
										(loopCity, pIter) = pVassal.firstCity(False)
										while loopCity:
												if not loopCity.isNone():
														if not loopCity.isHasReligion(iReligion):

																# mission automatically
																if loopCity.plot().getArea() != pUnit.plot().getArea():
																		loopCity.setHasReligion(iReligion, 1, 1, 0)
																		return

												(loopCity, pIter) = pVassal.nextCity(pIter, False)

		def getBuildingClassCountPlusOtherCitiesMaking(self, pPlayer, pCity, eBuilding, eBuildingClass):
				iAnzB = pPlayer.getBuildingClassCountPlusMaking(eBuildingClass)
				for iOrderCurrentCity in range(pCity.getOrderQueueLength()):
						pOrder = pCity.getOrderFromQueue(iOrderCurrentCity)
						if pOrder.eOrderType == OrderTypes.ORDER_CONSTRUCT and pOrder.iData1 == eBuilding:
								iAnzB -= 1
								break
				return iAnzB
