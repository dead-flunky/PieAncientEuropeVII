# Trade and Cultivation feature
# Trade and Cultivation feature
# From BoggyB
# Imports
from CvPythonExtensions import (CyGlobalContext, CyInterface, CyGame, plotXY,
											CyTranslator, CyMap, DirectionTypes,
											ColorTypes, UnitAITypes, CyPopupInfo,
											ButtonPopupTypes, plotDirection,
											CyAudioGame, InterfaceDirtyBits,
											plotDistance, FontSymbols, DomainTypes,
											MissionTypes, MissionAITypes, OrderTypes,
											ActivityTypes)
# import CvEventInterface
import CvUtil
import PAE_Unit
import PAE_Lists as L
import PAE_City
# Defines
gc = CyGlobalContext()

# Globals
iMaxCitiesSpecialBonus = 4 # Max Cities with Special Trade Bonus
iCitiesSpecialBonus = 0  # Cities with Special Trade Bonus
# PAE 7.24 Belohnung fuer einen Sonderauftrag
iSpecialOrderPriceFactor = 2 # Verkaufspreis mal
iSpecialOrderTroops = 2 # Anzahl Spezialeinheiten
iSpecialOrderAttitude = 2 # Haltung je Auftrag
iSpecialOrderAttitudeMax = 6 # ab dieser Sonderhaltung kein Zuwachs mehr

# Update (Ramk): CvUtil-Functions unpack an dict. You could directly use int, etc.

# Used keys for UnitScriptData:
# "x"/"y": coordinates of plots where bonus was picked up (merchants)
# "b": index of bonus stored in merchant/cultivation unit (only one at a time)
# "originCiv": original owner of the bonus stored in merchant (owner of the city where it was bought)

# For automated trade routes:
# "autX1"/"autX2"/"autY1"/"autY2": coordinates of cities in trade route
# "autB1": bonus bought in city 1/sold in city 2
# "autB2": bonus bought in city 2/sold in city 1
# "autA": if False, automated route is currently inactive
# "autLTC": latest turn when "doAutomateMerchant" was called for this unit. Sometimes it is called multiple times per turn, this prevents unnecessary calculations
# "autS": Runden ohne Bewegung zaehlen, ab 3 loescht doAutomateMerchant die Route
# "autW": 7.22 am Ziel (Stadt 2) aufwachen
# "autH": 7.22 verletzt zuerst in einer Routenstadt heilen

# Used keys for CityScriptData:
# "b": free bonuses acquired via turns and until which turn they are available,
# e.g. {43:4, 23:8, 12:10} key: bonus index (int), value: num turns (int)


def init():
		global iCitiesSpecialBonus

		# Bei jedem Laden/Start neu zaehlen (nicht nur einmal pro Civ-Sitzung)
		iCitiesSpecialBonus = 0
		iRange = gc.getMAX_PLAYERS()
		for i in range(iRange):
				loopPlayer = gc.getPlayer(i)
				if loopPlayer.isAlive() and not loopPlayer.isBarbarian():
						for loopCity in CvUtil.getCities(loopPlayer):
								if CvUtil.getScriptData(loopCity, ["tsb"], -1) != -1:
										iCitiesSpecialBonus += 1
				if iCitiesSpecialBonus >= iMaxCitiesSpecialBonus:
						iCitiesSpecialBonus = iMaxCitiesSpecialBonus
						break

# --- Trade in cities ---

# Unit stores bonus, owner pays, if UnitOwner != CityOwner: city owner gets money


def doBuyBonus(pUnit, eBonus, iCityOwner):

		if not pUnit.getUnitType() in L.LTradeUnits:
				return

		# PAE 7.11 (if not pUnit.canMove(): return)
		# PAE 7.12d
		#if not pUnit.canMove():
		#		bTradeRouteActive = int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0))
		#		if not bTradeRouteActive: return
		# PAe 7.12e:
		#if not pUnit.canMove():
		#		pUnit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
		#		return

		if eBonus != -1:
				iBuyer = pUnit.getOwner()
				pBuyer = gc.getPlayer(iBuyer)

				eUnitBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
				#if eBonus == eUnitBonus:
				#		#CyInterface().addMessage(iBuyer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Das haben wir bereits geladen.",)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#		return
				if eUnitBonus != -1:
						# Geladene Ressource automatisch verkaufen
						#CyInterface().addMessage(iBuyer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Geladene Ressource verkaufen.",)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						if pUnit.plot().isCity():
								doSellBonus(pUnit, pUnit.plot().getPlotCity())

				iPrice = int(_calculateBonusBuyingPrice(eBonus, iBuyer, iCityOwner, pUnit.plot()))
				if pBuyer.getGold() < iPrice:
						CyInterface().addMessage(iBuyer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_COLLECT_NO_GOODS", ("",)),
											None, 2, "Art/Interface/PlotPicker/Warning.dds", ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
						return
				pBuyer.changeGold(-iPrice)

				iGewinnGold = iPrice

				pSeller = gc.getPlayer(iCityOwner)
				if iBuyer != iCityOwner:
						# 20%
						iGewinnGold = int(iPrice / 5)  # * pSeller.getCurrentEra())
						pSeller.changeGold(iGewinnGold)

				CvUtil.addScriptData(pUnit, "b", eBonus)
				CvUtil.addScriptData(pUnit, "originCiv", iCityOwner)
				CvUtil.addScriptData(pUnit, "x", pUnit.getX())
				CvUtil.addScriptData(pUnit, "y", pUnit.getY())
				if pSeller.isHuman() and iBuyer != iCityOwner:
						sBonusName = gc.getBonusInfo(eBonus).getDescription()
						CyInterface().addMessage(iCityOwner, True, 10, CyTranslator().getText("TXT_KEY_BONUS_BOUGHT", (pBuyer.getName(), pBuyer.getCivilizationShortDescriptionKey(),
											pUnit.plot().getPlotCity().getName(), sBonusName, iGewinnGold)), "AS2D_COINS", 2, pUnit.getButton(), ColorTypes(8), pUnit.getX(), pUnit.getY(), True, True)

				if pBuyer.isHuman():
						CyInterface().addMessage(iBuyer, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_COLLECT_GOODS",
											(gc.getBonusInfo(eBonus).getDescription(), -iPrice)), "AS2D_COINS", 2, None, ColorTypes(13), 0, 0, False, False)

				#pUnit.finishMoves()
				#if pUnit.isHuman():
				#		PAE_Unit.doGoToNextUnit(pUnit)
				#pUnit.changeMoves(-60)

				# Dertuek : Refresh the unit info panel
				CyInterface().setDirty(InterfaceDirtyBits.InfoPane_DIRTY_BIT, True)
				# PAE 7.23 Kreise neu zeichnen
				CyInterface().setDirty(InterfaceDirtyBits.ColoredPlots_DIRTY_BIT, True)
				# PAE 7.24 Punkt in der Einheitenliste neu
				CyInterface().setDirty(InterfaceDirtyBits.PlotListButtons_DIRTY_BIT, True)

				return


def doSellBonus(pUnit, pCity):
		"""Unit's store is emptied, unit owner gets money, city gets bonus, research push"""
		eBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
		if eBonus != -1:
				iPrice = int(calculateBonusSellingPrice(pUnit, pCity, 0))
				iBuyer = pCity.getOwner()
				pBuyer = gc.getPlayer(iBuyer)
				iSeller = pUnit.getOwner()
				pSeller = gc.getPlayer(iSeller)

				pSeller.changeGold(iPrice)
				sBonusName = gc.getBonusInfo(eBonus).getDescription()

				# default: iSeller weil auch der Getreidekarren sein Gut abladen kann
				iOriginCiv = CvUtil.getScriptData(pUnit, ["originCiv"], iSeller)  # where the goods come from
				# Debug
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "Trade: OriginCiv: " + str(iOriginCiv) + " | Buyer: " + str(iBuyer) + " | " + pSeller.getName() + " | " + gc.getBonusInfo(eBonus).getDescription(), None, 2, None, ColorTypes(8), 0, 0, False, False)

				# Forschungbonus
				iGewinnWissen = 0
				# Handelsstrasse
				# City Free Bonus
				# Bonus Spezialauftrag

				if iOriginCiv != iBuyer:
						iGewinnWissen = int((iPrice / 10) * pSeller.getCurrentEra())
						_doResearchPush(iBuyer, iGewinnWissen)

						# Trade route / Handelsstrasse
						doBuildTradeRoad(pUnit, pCity)

						_doCityProvideBonus(pCity, eBonus, 3)

						# Special Order Check
						if eBonus in L.LBonusLuxury + L.LBonusRarity:
								# PAE 7.24 erfuellter Auftrag: doppelter Verkaufspreis, der Forschungsbonus des Kaeufers rechnet mit dem einfachen
								if _doCheckCitySpecialBonus(pUnit, pCity, eBonus):
										pSeller.changeGold(iPrice * (iSpecialOrderPriceFactor - 1))
										iPrice *= iSpecialOrderPriceFactor

						# Buyer bekommt +1 zum Seller: 5%
						if not pBuyer.isHuman() and eBonus in L.LBonus4Units and not pBuyer.hasBonus(eBonus):
								if CvUtil.myRandom(20, "LBonus4Units") == 1:
										pBuyer.AI_changeAttitudeExtra(iSeller, 1)
										if pSeller.isHuman():
												CyInterface().addMessage(iSeller, True, 10, CyTranslator().getText("TXT_KEY_BONUS_SOLD3", (pBuyer.getName(),
												pBuyer.getCivilizationShortDescriptionKey(), sBonusName)), None, 2, None, ColorTypes(13), pUnit.getX(), pUnit.getY(), False, False)

				if pBuyer.isHuman() and iBuyer != iSeller:
						CyInterface().addMessage(iBuyer, True, 10, CyTranslator().getText("TXT_KEY_BONUS_SOLD", (pSeller.getName(), pSeller.getCivilizationShortDescriptionKey(),
						pCity.getName(), sBonusName, iGewinnWissen)), None, 2, None, ColorTypes(8), pUnit.getX(), pUnit.getY(), False, False)
				if pSeller.isHuman():
						CyInterface().addMessage(iSeller, True, 10, CyTranslator().getText("TXT_KEY_BONUS_SOLD2", (pCity.getName(), pBuyer.getCivilizationShortDescriptionKey(),
						sBonusName, iPrice, iGewinnWissen)), None, 2, None, ColorTypes(8), pUnit.getX(), pUnit.getY(), False, False)

				# Coin sound
				if iSeller == gc.getGame().getActivePlayer() or iBuyer == gc.getGame().getActivePlayer():
						CyAudioGame().Play2DSound("AS2D_COINS")

				CvUtil.removeScriptData(pUnit, "b")
				# DERTUEK
				CvUtil.removeScriptData(pUnit, "x")
				CvUtil.removeScriptData(pUnit, "y")
				CvUtil.removeScriptData(pUnit, "originCiv")

				# Dertuek : Refresh the unit info panel
				CyInterface().setDirty(InterfaceDirtyBits.InfoPane_DIRTY_BIT, True)
				# PAE 7.23 Kreise neu zeichnen
				CyInterface().setDirty(InterfaceDirtyBits.ColoredPlots_DIRTY_BIT, True)

				pUnit.finishMoves()
				#PAE_Unit.doGoToNextUnit(pUnit)

# Handelsstrasse erstellen


def doBuildTradeRoad(pUnit, pCity):
		# Inits
		eBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
		iBuyer = pCity.getOwner()
		pBuyer = gc.getPlayer(iBuyer)
		iSeller = pUnit.getOwner()
		pSeller = gc.getPlayer(iSeller)

		#iTech = gc.getInfoTypeForString("TECH_THE_WHEEL2")
		# if not gc.getTeam(pBuyer.getTeam()).isHasTech(iTech) or not gc.getTeam(pSeller.getTeam()).isHasTech(iTech): return

		# Chance
		#if pBuyer.hasBonus(eBonus):

		# wenn die Stadt den Bonus bereits hat
		if CvUtil.hasBonusIgnoreFreeBonuses(pCity, eBonus):
				iChance = 5
		else:
				# Better resources increase chance
				if eBonus in L.LBonusLuxury:
						iChance = 15
				elif eBonus in L.LBonusRarity:
						iChance = 25
				elif eBonus in L.LBonusStrategic:
						iChance = 20
				else:
						iChance = 10
		#iChance = 100

		iRand = CvUtil.myRandom(100, "Handelsstrasse")
		# Debug
		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "Trade Route (iRand:iChance): " + str(iRand) + " : " + str(iChance) + " | " + pSeller.getName(), None, 2, None, ColorTypes(8), 0, 0, False, False)
		#iChance = 100
		if iRand < iChance:
				iRouteType = gc.getInfoTypeForString("ROUTE_TRADE_ROAD")
				iRouteType2 = gc.getInfoTypeForString("ROUTE_ROMAN_ROAD")  # Roman Road
				pCity2 = None

				# Schiffe: Hafenstadt -> Hauptstadt
				if pUnit.getDomainType() == gc.getInfoTypeForString("DOMAIN_SEA"):
						pCity2 = pBuyer.getCapitalCity()
						# ohne Hauptstadt (z. B. Barbaren) keine Handelsstrasse, plot() waere None -> CtD in calculatePathDistance
						if pCity2.isNone():
								pSource = None
						else:
								pSource = pCity2.plot()
								# Nur zur Hauptstadt, wenn diese in einem bestimmten Bereich liegt
								#  0 = WORLDSIZE_DUEL
								#  1 = WORLDSIZE_TINY
								#  2 = WORLDSIZE_SMALL
								#  3 = WORLDSIZE_STANDARD
								#  4 = WORLDSIZE_LARGE
								#  5 = WORLDSIZE_HUGE
								iMapSize = gc.getMap().getWorldSize()
								iDistance = gc.getMap().calculatePathDistance(pCity.plot(), pSource)
								if iDistance == -1 or iDistance > 8 + iMapSize * 2:
										pSource = None
				# Landeinheiten: Stadt A -> B
				else:
						iOriginX = CvUtil.getScriptData(pUnit, ["x"], -1)
						iOriginY = CvUtil.getScriptData(pUnit, ["y"], -1)
						pSource = CyMap().plot(iOriginX, iOriginY)
				pDest = pCity.plot()

				if pSource is not None and not pSource.isNone():
						if pSource.isCity():
								#CyInterface().addMessage(iSeller, True, 10, "Vor Traderoute", None, 2, None, ColorTypes(8), pUnit.getX(), pUnit.getY(), False, False)
								pPlotTradeRoad = getPlotTradingRoad(pSource, pDest)
								if pCity2 == None:
										pCity2 = pSource.getPlotCity()

								# Debug
								# if pPlotTradeRoad == None:
								#		CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "Keine Handelsstrasse moeglich.", None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), -1, -1, False, False)
								# else:
								#		sz = "TRADEROAD x|y: " + str(pPlotTradeRoad.getX()) + "|" + str(pPlotTradeRoad.getY())
								#		CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, sz, None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pPlotTradeRoad.getX(), pPlotTradeRoad.getY(), True, True)
								#CyInterface().addMessage(iSeller, True, 10, "Nach Traderoute", None, 2, None, ColorTypes(8), pUnit.getX(), pUnit.getY(), False, False)

								if pPlotTradeRoad != None:
										pPlotTradeRoad.setRouteType(iRouteType)
										if pBuyer.isHuman():
												sMessage = CyTranslator().getText("TXT_KEY_TRADE_ROUTE_BUILT", (pSeller.getName(), pSeller.getCivilizationShortDescriptionKey(), pCity.getName(), pCity2.getName()))
												CyInterface().addMessage(iBuyer, True, 10, sMessage, "AS2D_WELOVEKING", 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pPlotTradeRoad.getX(), pPlotTradeRoad.getY(), True, True)
												#CvUtil.pyPrint(sMessage)
										if pSeller.isHuman() and iBuyer != iSeller:
												sMessage = CyTranslator().getText("TXT_KEY_TRADE_ROUTE_BUILT2", (pCity.getName(), pCity2.getName()))
												CyInterface().addMessage(iSeller, True, 10, sMessage, "AS2D_WELOVEKING", 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pPlotTradeRoad.getX(), pPlotTradeRoad.getY(), True, True)
												#CvUtil.pyPrint(sMessage)
										if iBuyer != iSeller and iSeller == gc.getGame().getActivePlayer() or iBuyer == gc.getGame().getActivePlayer():
												CyAudioGame().Play2DSound("AS2D_WELOVEKING")

								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "Handelsroute erstellt", None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pPlotTradeRoad.getX(), pPlotTradeRoad.getY(), True, True)

				# Sobald von einer Stadt 3 Handelsstrassen (bzw 2 bei einer Kuestenstadt) weggehen,
				# wird es zum Handelszentrum (Building: 100% auf Trade Routes)
				iBuilding = gc.getInfoTypeForString("BUILDING_HANDELSZENTRUM")
				if not pCity.isHasBuilding(iBuilding):
						iMax = 3
						if pCity.isCoastal(4):
								iMax = 2
						if getTradeRoadExits(pCity, [iRouteType, iRouteType2]) >= iMax:
								pCity.setNumRealBuilding(iBuilding, 1)
								if pCity.getOwner() == gc.getGame().getActivePlayer():
										sMessage = CyTranslator().getText("TXT_KEY_TRADE_ROUTE_HANDELSZENTRUM", (pCity.getName(),))
										CyInterface().addMessage(pCity.getOwner(), True, 10, sMessage, "AS2D_WELOVEKING", 2, gc.getBuildingInfo(iBuilding).getButton(), ColorTypes(10), pCity.getX(), pCity.getY(), True, True)
										#CvUtil.pyPrint(sMessage)


# 7.19.2 Zaehlt Strassenausgaenge einer Stadt
# Ein Nachbarfeld zaehlt nur, wenn die Strasse von dort weiter nach aussen fuehrt
def getTradeRoadExits(pCity, lRouteTypes):
		iX = pCity.getX()
		iY = pCity.getY()
		iAnz = 0
		for dx in range(-1, 2):
				for dy in range(-1, 2):
						if dx == 0 and dy == 0:
								continue
						pLoopPlot = plotXY(iX, iY, dx, dy)
						if pLoopPlot is None or pLoopPlot.isNone() or pLoopPlot.getRouteType() not in lRouteTypes:
								continue
						bExit = False
						for ex in range(-1, 2):
								for ey in range(-1, 2):
										if max(abs(dx + ex), abs(dy + ey)) != 2:
												continue
										pOuterPlot = plotXY(iX, iY, dx + ex, dy + ey)
										if pOuterPlot is not None and not pOuterPlot.isNone() and pOuterPlot.getRouteType() in lRouteTypes:
												bExit = True
												break
								if bExit:
										break
						if bExit:
								iAnz += 1
		return iAnz


# Gibt Plot zurueck, auf dem das naechste Handelsstrassen-Stueck entstehen soll bzw. ob die Strasse schon fertig ist. Von Pie.
def getPlotTradingRoad(pSource, pDest):
		bDebug = False
		# Nur auf gleichem Kontinent
		if pSource.getArea() == pDest.getArea():
				iSourceX = pSource.getX()
				iSourceY = pSource.getY()
				iDestX = pDest.getX()
				iDestY = pDest.getY()

				# Debug
				if bDebug:
					sz = "Source x|y: " + str(iSourceX) + "|" + str(iSourceY)
					CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, sz, None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), iSourceX, iSourceY, True, True)
					sz = "Dest x|y: " + str(iDestX) + "|" + str(iDestY)
					CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, sz, None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), iDestX, iDestY, True, True)

				# Die nähesten 3 Plots zur Source-Stadt
				p = [None, None, None]
				# Ob diese Hills sind
				h = [0, 0, 0]

				# wenn pSource = pTarget (Haendler ueber Schiff im Hafen)
				if iSourceX != iDestX or iSourceY != iDestY:
						# ROUTE_ROMAN_ROAD = Roman Road
						LTradeRoads = [
								gc.getInfoTypeForString("ROUTE_TRADE_ROAD"),
								gc.getInfoTypeForString("ROUTE_ROMAN_ROAD")
						]
						bSourceGerade = False
						bNewRoute = False

						# Wenn die Stadt noch keine Handelsstrasse hat
						if pDest.getRouteType() not in LTradeRoads:
								return pDest

						# Update 6.12 - Liegt eine Stadt im Vektorbereich, wird diese die temporäre Quelle (sofern sie noch keine Handelsstraße hat)
						iX = iDestX
						iY = iDestY
						if iDestX < iSourceX:
								i = 1
						else:
								i = -1
						if iDestY < iSourceY:
								j = 1
						else:
								j = -1
						bBreak = False
						while iX != iSourceX + i:
								iY = iDestY
								while iY != iSourceY + j:

										# Debug
										if bDebug:
											sz = " x|y:" + str(iX) + "|" + str(iY)
											CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, sz, None, 2, "", ColorTypes(10), 0, 0, 0, 0)

										loopPlot = gc.getMap().plot(iX, iY)
										if not loopPlot.isNone():
												if not loopPlot.isPeak() and not loopPlot.isWater():

														# gibt es bereits eine Strasse an der Y-Achse dieses Bereichs?
														if loopPlot.getRouteType() in LTradeRoads:
																iY += j
																continue

														if loopPlot.isCity():
																# wenn die Stadt keine Handelsstrasse hat, is sie fix
																if loopPlot.getRouteType() not in LTradeRoads:
																		pSource = loopPlot
																		iSourceX = pSource.getX()
																		iSourceY = pSource.getY()
																		bBreak = True
																		bNewRoute = True
																		break

										iY += j
								if bBreak:
										break
								iX += i

						# Herausfinden, ob bei pSource eine GERADE Strasse gebaut wurde
						# um zu verhindern, dass 2 Routen erstellt werden:
						#-------#
						#   --X #
						#  / /  #
						# X--   #
						#-------#
						# wenn es noch keine Strasse in der Stadt gibt => egal
						# wenn es eine Strasse gibt, dann den Umkreis checken
						if pSource.getRouteType() in LTradeRoads or bNewRoute:
								iBest = 0
								for i in range(3):
										for j in range(3):
												# PAE 7.24 or statt and, sonst wurden nur die schraegen Felder geprueft
												if i != 1 or j != 1:
														loopPlot = gc.getMap().plot(iSourceX + i - 1, iSourceY + j - 1)
														if not loopPlot.isNone():
																if loopPlot.getRouteType() in LTradeRoads:
																		iTmp = gc.getMap().calculatePathDistance(loopPlot, pDest)
																		if iTmp == -1:
																				continue
																		if iBest == 0:
																				iBest = iTmp

																		if iTmp == iBest and (i == 1 or j == 1):
																				bSourceGerade = True
																		elif iTmp < iBest:
																				iBest = iTmp
																				bSourceGerade = (i == 1 or j == 1)

						# Den naechsten Plot fuer die Handelsstrasse herausfinden
						iBestX = iDestX
						iBestY = iDestY
						pBest = None
						# 7.21: besuchte Felder merken, sonst Endlosschleife am Flussufer
						# Flussfelder sind Wasser und werden ausgelassen, der Weg laeuft aber ueber die Furt
						lVisited = [(iBestX, iBestY)]
						iSteps = 0
						while iBestX != iSourceX or iBestY != iSourceY:
								iSteps += 1
								if iSteps > CyMap().getGridWidth() + CyMap().getGridHeight():
										return None
								i = 0
								j = 0
								iBest = 0
								# PAE 7.24 gleich nahe Felder mit Handelsstrasse
								lRoadPlots = []
								for i in range(3):
										for j in range(3):
												iX = iBestX + i - 1
												iY = iBestY + j - 1
												loopPlot = gc.getMap().plot(iX, iY)
												if not loopPlot.isNone():
														if not loopPlot.isPeak() and not loopPlot.isWater():
																# nur Plot mit Strasse zulassen
																# if loopPlot.getRouteType() != -1:
																iTmp = gc.getMap().calculatePathDistance(loopPlot, pSource)

																# Debug
																if bDebug:
																	sz = "S:" + str(iSourceX)+"|"+str(iSourceY) + " D:" + str(iDestX)+"|"+str(iDestY)
																	sz += " x|y:" + str(iX) + "|" + str(iY)
																	sz += " iTmp:" + str(iTmp) + " iBest:" + str(iBest) + " bSG:" + str(bSourceGerade) + " bTR:" + str(bNewRoute)
																	CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, sz, None, 2, "", ColorTypes(10), 0, 0, 0, 0)

																# Beenden, wenn kein Weg moeglich
																if iTmp == -1:
																		return None
																# wenn Distanz null ist, wurde der letzte Plot gefunden
																elif iTmp == 0:
																		if loopPlot.getRouteType() in LTradeRoads:
																				return None
																		return loopPlot

																if iBest == 0 or iTmp < iBest:
																		lRoadPlots = []
																if (iBest == 0 or iTmp <= iBest) and loopPlot.getRouteType() in LTradeRoads:
																		lRoadPlots.append(loopPlot)

																if iBest == 0 or iTmp < iBest:
																		iBest = iTmp
																		pBest = loopPlot
																		p = [loopPlot, None, None]
																		if loopPlot.isHills():
																				h[0] = 1
																elif iTmp == iBest:
																		if p[1] == None:
																				p[1] = loopPlot
																				if loopPlot.isHills():
																						h[1] = 1
																		elif p[2] == None:
																				p[2] = loopPlot
																				if loopPlot.isHills():
																						h[2] = 1
								# for range 3

								if pBest == None:
										return None
								# Staedte immer bevorzugen
								elif p[0] != None and p[0].isCity():
										pBest = p[0]
								elif p[1] != None and p[1].isCity():
										pBest = p[1]
								elif p[2] != None and p[2].isCity():
										pBest = p[2]
								# PAE 7.24 vorhandene Handelsstrasse weiterbenutzen statt eine zweite daneben zu bauen
								elif lRoadPlots:
										pBest = lRoadPlots[0]
								else:
										# Plots mit Hills ausnehmen
										if not ((p[0] == None or h[0]) and (p[1] == None or h[1]) and (p[2] == None or h[2])) or not (not h[0] and not h[1] and not h[2]):
												if h[0]:
														p[0] = None
												if h[1]:
														p[1] = None
												if h[2]:
														p[2] = None

										# 2 Hills 1 flatland
										if p[0] != None and not h[0] and (h[1] and h[2]): pBest = p[0]
										if p[1] != None and not h[1] and (h[0] and h[2]): pBest = p[1]
										if p[2] != None and not h[2] and (h[0] and h[1]): pBest = p[2]

										# wenn es nur mehr gerade zur Stadt geht (= ignoriert Hills)
										if p[0] != None and (p[0].getX() == iSourceX or p[0].getY() == iSourceY):
												pBest = p[0]
										elif p[1] != None and (p[1].getX() == iSourceX or p[1].getY() == iSourceY):
												pBest = p[1]
										elif p[2] != None and (p[2].getX() == iSourceX or p[2].getY() == iSourceY):
												pBest = p[2]
										# Bei gleichen Entfernungen (max. 3 Moeglichkeiten: schraeg - gerade (- schraeg))
										# Wenn bei der Quelle eine GERADE Strasse verlaeuft, dann schraeg bauen. Sonst umgekehrt.
										elif p[1] != None and not bSourceGerade:
												pBest = p[1]
										else:
												if p[0] != None:
														pBest = p[0]
												if p[1] != None and (abs(pBest.getX() - iSourceX) > abs(p[1].getX() - iSourceX) or abs(pBest.getY() - iSourceY) > abs(p[1].getY() - iSourceY)):
														pBest = p[1]
												if p[2] != None and (abs(pBest.getX() - iSourceX) > abs(p[2].getX() - iSourceX) or abs(pBest.getY() - iSourceY) > abs(p[2].getY() - iSourceY)):
														pBest = p[2]

								if pBest.getRouteType() not in LTradeRoads:
										return pBest

								iBestX = pBest.getX()
								iBestY = pBest.getY()
								# 7.21: kein Fortschritt, Strasse endet am Fluss
								if (iBestX, iBestY) in lVisited:
										return None
								lVisited.append((iBestX, iBestY))
						# while end
		return None


# Baut einen Pfad zur nächsten Stadt. (Pie)
def setPath2City(iPlayer, pSource):

		# Wenn kein gültiger Spieler oder bereits eine Strasse auf dem Plot
		if iPlayer == -1 or pSource.isRoute() or pSource.isWater():
				return

		# Wenn keine Bonusressource am Plot ist
		#if pSource.getBonusType(-1) == -1:
		#		return

		pDest = None
		pPlayer = gc.getPlayer(iPlayer)
		iRoad = gc.getInfoTypeForString("ROUTE_PATH")

		# Zu Beginn: Auf der Ressource (pSource) einen Pfad setzen
		pSource.setRouteType(iRoad)

		# Näheste Stadt anpeilen
		iDistance = 0
		iBestDistance = 99
		for loopCity in CvUtil.getCities(pPlayer):
				if not loopCity.isNone():
						iDistance = gc.getMap().calculatePathDistance(loopCity.plot(), pSource)
						if iDistance >= 0 and iDistance < iBestDistance:
								iBestDistance = iDistance
								pDest = loopCity.plot()

		if pDest == None:
				return

		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, u"Distance: " + str(iBestDistance), None, 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pSource.getX(), pSource.getY(), True, True)

		# Nur auf gleichem Kontinent
		if pSource.getArea() == pDest.getArea():
				iSourceX = pSource.getX()
				iSourceY = pSource.getY()
				iDestX = pDest.getX()
				iDestY = pDest.getY()

				# Die nähesten 3 Plots zur Source-Stadt
				p = [None, None, None]
				# Ob diese Hills sind
				h = [0, 0, 0]

				pBest = None
				while iDestX != iSourceX or iDestY != iSourceY:

						i = 0
						j = 0
						iBest = 0
						for i in range(3):
								for j in range(3):
										loopPlot = gc.getMap().plot(iSourceX + i - 1, iSourceY + j - 1)

										if not loopPlot.isNone():
												# Gleicher Plot wie die neue Modernisierung
												if loopPlot.getX() == iSourceX and loopPlot.getY() == iSourceY:
														continue
												# Bei Städten oder einem Plot einer Straße, beenden
												if loopPlot.isCity() or loopPlot.isRoute():
														return

												if not loopPlot.isPeak() and not loopPlot.isWater():

														iTmp = gc.getMap().calculatePathDistance(loopPlot, pDest)
														# Beenden, wenn kein Weg moeglich
														if iTmp == -1:
																return
														# wenn Distanz null ist, wurde der letzte Plot gefunden
														elif iTmp == 0:
																return

														if iBest == 0 or iTmp < iBest:
																iBest = iTmp
																pBest = loopPlot
																p = [loopPlot, None, None]
																if loopPlot.isHills():
																		h[0] = 1
														elif iTmp == iBest:
																if p[1] == None:
																		p[1] = loopPlot
																		if loopPlot.isHills():
																				h[1] = 1
																elif p[2] == None:
																		p[2] = loopPlot
																		if loopPlot.isHills():
																				h[2] = 1

						# 7.21: kein Nachbarfeld moeglich, zB nur Fluss und Berge
						# continue lief hier endlos, weil sich die Quelle nie aendert
						if pBest == None:
								return

						# Plots mit Hills ausnehmen
						if not ((p[0] == None or h[0]) and (p[1] == None or h[1]) and (p[2] == None or h[2])) or not (not h[0] and not h[1] and not h[2]):
								if h[0]:
										p[0] = None
								if h[1]:
										p[1] = None
								if h[2]:
										p[2] = None

								# wenn es nur mehr gerade zur Stadt geht (= ignoriert Hills)
								if p[0] != None and (p[0].getX() == iDestX or p[0].getY() == iDestY):
										pBest = p[0]
								elif p[1] != None and (p[1].getX() == iDestX or p[1].getY() == iDestY):
										pBest = p[1]
								elif p[2] != None and (p[2].getX() == iDestX or p[2].getY() == iDestY):
										pBest = p[2]
								else:
										if p[0] != None:
												pBest = p[0]
										if p[1] != None and (abs(pBest.getX() - iDestX) > abs(p[1].getX() - iDestX) or abs(pBest.getY() - iDestY) > abs(p[1].getY() - iDestY)):
												pBest = p[1]
										if p[2] != None and (abs(pBest.getX() - iDestX) > abs(p[2].getX() - iDestX) or abs(pBest.getY() - iDestY) > abs(p[2].getY() - iDestY)):
												pBest = p[2]

						# Trampelpfad bauen
						if pBest:
								pBest.setRouteType(iRoad)

				# while end
		return


# Player gets research points for current project (called when foreign goods are sold to player's cities)
def _doResearchPush(iPlayer1, iValue1):
		pPlayer1 = gc.getPlayer(iPlayer1)
#    pPlayer2 = gc.getPlayer(iPlayer2)
		pTeam1 = gc.getTeam(pPlayer1.getTeam())
#    pTeam2 = gc.getTeam(pPlayer2.getTeam())
		eTech1 = pPlayer1.getCurrentResearch()
#    eTech2 = pPlayer2.getCurrentResearch()
		if eTech1 != -1:
				pTeam1.changeResearchProgress(eTech1, iValue1, iPlayer1)
#    if eTech2 != -1: pTeam2.changeResearchProgress(eTech2, iValue2, iPlayer2)

# City can use bonus for x turns


def _doCityProvideBonus(pCity, eBonus, iTurn):
		# ScriptData value is dict, e.g. {43:4; 23:8; 12:10}
		# Key is 'iBonus' and value is 'iTurns'
		bonusDict = CvUtil.getScriptData(pCity, ["b"], {})

		# compatibility
		if isinstance(bonusDict, str):
				# Konvertiere altes Format "iB,iTurn;..." in dict
				tmp = [paar.split(",") for paar in str(bonusDict).split(";")]
				bonusDict = dict([map(int, pair) for pair in tmp])

		if str(eBonus) not in bonusDict:
				pCity.changeFreeBonus(eBonus, 1)

		# Addiere alten und neuen Rundenwert
		iCurrentTurn = gc.getGame().getGameTurn()

		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "1 dict string: " + str(bonusDict), None, 2, None, ColorTypes(8), 0, 0, False, False)

		iTurn += iCurrentTurn
		dictNew = {str(eBonus): iTurn}
		bonusDict.update(dictNew)

		#bonusDict[eBonus] = iTurn + bonusDict.setdefault(eBonus, iCurrentTurn)
		#bonusDict[eBonus] = iTurn + iCurrentTurn
		CvUtil.addScriptData(pCity, "b", bonusDict)

		#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, "2 dict string: " + str(bonusDict), None, 2, None, ColorTypes(8), 0, 0, False, False)


# Called each turn (onCityDoTurn, EventManager), makes sure free bonus disappears after x turns
def doCityCheckFreeBonuses(pCity):
		bonusDict = CvUtil.getScriptData(pCity, ["b"], {})
		bUpdate = False
		# compatibility
		if isinstance(bonusDict, str):
				# Konvertiere altes Format "iB,iTurn;..." in dict
				tmp = [paar.split(",") for paar in str(bonusDict).split(";")]
				bonusDict = dict([map(int, pair) for pair in tmp])
				bUpdate = True

		lRemove = []
		lAdd = {}
		for eBonus in bonusDict:
				iTurn = bonusDict[eBonus]

				# alte Saves korrigieren str->int
				if isinstance(eBonus, str):
						lRemove.append(eBonus)
						eBonus = int(eBonus)
						lAdd[eBonus] = iTurn

				if iTurn <= gc.getGame().getGameTurn():
						pCity.changeFreeBonus(eBonus, -1)  # Time over: remove bonus from city
						lRemove.append(eBonus)
						bUpdate = True

		# alte Saves korrigieren str->int
		bonusDict.update(lAdd)

		for eBonus in lRemove:
				bonusDict.pop(eBonus, None)
		if bUpdate:
				CvUtil.addScriptData(pCity, "b", bonusDict)

		# Bonusgüter auf einsamen 1-Feld-Inseln (redge)
		addUnreachableBonusesToCity(pCity)

# ---------------------------------------------------------------
# Feature von redge
# Bsp: 1-Feld-Inseln: Bonusresourcen mit Wirtschaftsmodernisierungen sind nicht im Handelsnetz


def addUnreachableBonusesToCity(pCity):

		# nur mit Handelsposten möglich
		if not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_TRADEPOST")):
				return

		iCityTeam = pCity.getTeam()
		for i in range(gc.getNUM_CITY_PLOTS()):
				pLoopPlot = pCity.getCityIndexPlot(i)
				if pLoopPlot is not None and not pLoopPlot.isNone():

						# doch deaktiv weil Bsp: Bonus auf der Krim, Feind dazwischen.
						# if pLoopPlot.getArea() == pCity.plot().getArea(): continue

						if pLoopPlot.getRouteType() == -1:
								continue

						iBonus = pLoopPlot.getBonusType(iCityTeam)
						iImprovement = pLoopPlot.getImprovementType()

						if iBonus == -1 or iImprovement == -1:
								continue

						if pCity.hasBonus(iBonus):
								continue

						if gc.getImprovementInfo(iImprovement).isImprovementBonusMakesValid(iBonus):
								_doCityProvideBonus(pCity, iBonus, 1)
# ---------------------------------------------------

# Creates popup with all the affordable bonuses for UnitOwner (bonuses too expensive for UnitOwner are cut)


def doPopupChooseBonus(pUnit, pCity):
		if pCity is None or pCity.isNone() or pUnit is None or pUnit.isNone():
				return False

		iBuyer = pUnit.getOwner()

		# Dies soll doppelte Popups in PB-Spielen vermeiden.
		if iBuyer == gc.getGame().getActivePlayer():

				iSeller = pCity.getOwner()
				lGoods1 = getCitySaleableGoods(pCity, iBuyer)
				# PAE 7.11e: Importierte Waren
				lGoodsX = getCitySaleableGoodsAll(pCity)
				lGoods2 = list(set(lGoodsX) - set(lGoods1))
				lGoods = lGoods1 + lGoods2

				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_CHOOSE_BONUS", ("", )))
				popupInfo.setOnClickedPythonCallback("popupTradeChooseBonus")
				popupInfo.setData1(pUnit.getOwner())
				popupInfo.setData2(pUnit.getID())

				for eBonus in lGoods:
						sText = u""
						sBonusDesc = gc.getBonusInfo(eBonus).getDescription()
						iPrice = _calculateBonusBuyingPrice(eBonus, iBuyer, iSeller, pUnit.plot())
						iBonusOwned = gc.getPlayer(iBuyer).getNumAvailableBonuses(eBonus)
						if eBonus in lGoods2: sText += CyTranslator().getText("[ICON_TRADE]", ())
						sText += CyTranslator().getText("TXT_KEY_BUY_BONUS", (sBonusDesc, iPrice, iBonusOwned))
						sBonusButton = gc.getBonusInfo(eBonus).getButton()
						popupInfo.addPythonButton(sText, sBonusButton)

				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
				popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
				popupInfo.addPopup(iBuyer)

# --- End of trade in cities

# --- Price stuff (trade) ---

# Basis value for each bonus
# auch in TXT_KEY_TRADE_ADVISOR_WERT_PANEL

# Basiswert
def getBonusValue(eBonus):
		#if eBonus == -1 or eBonus in L.LBonusUntradeable:
		#		return 0
		if eBonus in L.LBonusCorn + L.LBonusLivestock + L.LBonusPlantation + L.LBonusCultivatableCoast:
				return 10
		elif eBonus in L.LBonusLuxury:
				return 20
		elif eBonus in L.LBonusRarity:
				return 25
		return 15  # strategic bonus ressource


# Price player pays for buying bonus
# Einkauf in eigener Stadt: Basiswert
# Einkauf in fremder Stadt: Basiswert + Haltung * 5%
# PAE 7.11e: Einkauf von importierter Ware *2
def _calculateBonusBuyingPrice(eBonus, iBuyer, iSeller, pPlot):
		if iBuyer == -1 or iSeller == -1:
				return -1

		# Bis zu Currency keine Kosten
		#pTeam = gc.getTeam(gc.getPlayer(iBuyer).getTeam())
		#if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_CURRENCY")):
		#	return 0

		# Basiswert
		iValue = getBonusValue(eBonus)

		# PAE 7.11e: Importierte Ware
		if pPlot.isCity():
			pCity = pPlot.getPlotCity()
			iValue = checkBonusImport(pCity, eBonus, iValue)

		if iBuyer == iSeller:
				return iValue
		else:
				# Vasallen ebenfalls iValue
				if gc.getTeam(gc.getPlayer(iSeller).getTeam()).isVassal(gc.getPlayer(iBuyer).getTeam()):
						return iValue

				# Furious = 0, Annoyed = 1, Cautious = 2, Pleased = 3, Friendly = 4
				iAttitudeModifier = 125 - 5 * gc.getPlayer(iBuyer).AI_getAttitude(iSeller)
		return (iValue * iAttitudeModifier) // 100


# Money player gets for selling bonus
# Verkauf: Basiswert
# Distanzbonus
# pro Stadtpop: +1%
# Resi nicht vorhanden: +20%
# pro Wunder: 5%
# pro Haltung des Gegenübers (interner Handel = 0%): +5%
# Karren und Karawane mehr +50% mehr Gewinn
# -----------------------
# Gewinn = ZwSumme - calculateDistanceMaintenanceTimes100() / 10 (in %)
def calculateBonusSellingPrice(pUnit, pCity, bCalcOnly, iBonus2=-1):

		if not pUnit.getUnitType() in L.LTradeUnits:
				return -1

		# Bis zu Currency keine Kosten
		#pTeam = gc.getTeam(gc.getPlayer(pUnit.getOwner()).getTeam())
		#if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_CURRENCY")):
		#	return 0

		if bCalcOnly:
				if iBonus2 == -1:
						# Selling Bonus1 from city 1 to city 2
						eBonus = CvUtil.getScriptData(pUnit, ["autB1"], -1)
						iX = CvUtil.getScriptData(pUnit, ["autX1"], -1)
						iY = CvUtil.getScriptData(pUnit, ["autY1"], -1)
				else:
						# Selling Bonus2 from city 2 to city 1
						eBonus = iBonus2
						iX = CvUtil.getScriptData(pUnit, ["autX2"], -1)
						iY = CvUtil.getScriptData(pUnit, ["autY2"], -1)
		else:
				eBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
				iX = CvUtil.getScriptData(pUnit, ["x"], -1)
				iY = CvUtil.getScriptData(pUnit, ["y"], -1)
		if eBonus == -1:
				return -1
		#iSeller = CvUtil.getScriptData(pUnit, ["originCiv"], pUnit.getOwner())
		iSeller = pUnit.getOwner() # PAE 7.14
		iBuyer = pCity.getOwner()

		# if CvUtil.hasBonusIgnoreFreeBonuses(pCity, eBonus): # allows "cancellation" of buying / Bonus direkt nach Einkauf wieder verkaufen (ohne Gewinn)
		#    return _calculateBonusBuyingPrice(eBonus, iSeller, iBuyer, pUnit.plot()) # Switch positions of seller and buyer

		# Einkauf und Verkauf in der gleichen Stadt (=> undo)
		if not bCalcOnly and pUnit.getX() == iX and pUnit.getY() == iY:
				return _calculateBonusBuyingPrice(eBonus, iSeller, iBuyer, pUnit.plot())  # Switch positions of seller and buyer

		iDistance = plotDistance(iX, iY, pCity.getX(), pCity.getY()) - 1
		return _calcSellingValue(pCity, eBonus, iDistance, iSeller, pUnit.getUnitType(), not pCity.hasBonus(eBonus))


# PAE 7.24: Verkaufswert, gemeinsam fuer Verkauf und Profitanzeige
# Basiswert + Population + Distanz + Wunderbonus + Haltung + Verfuegbarkeit - Korruption
# bMissing: Stadt hat dieses Bonusgut nicht im Handelsnetz
def _calcSellingValue(pCity, eBonus, iDistance, iMerchant, iUnitType, bMissing):
		iBuyer = pCity.getOwner()
		iModifier = 125
		if bMissing:
				iModifier += 50
		else:
				iModifier -= 25
		# Wunderbonus
		iModifier += pCity.getNumWorldWonders() * 10
		# Furious = 0, Annoyed = 1, Cautious = 2, Pleased = 3, Friendly = 4
		if iMerchant != iBuyer:
				iModifier += 5 * gc.getPlayer(iMerchant).AI_getAttitude(iBuyer)

		# Distanz: pro 5 Felder +1 Gold
		iSum = getBonusValue(eBonus) * (pCity.getPopulation() + iModifier) // 100 + iDistance // 5
		iSum -= pCity.calculateDistanceMaintenance()

		# Karren oder Karawane bringen mehr Gewinn
		if iUnitType == gc.getInfoTypeForString("UNIT_TRADE_MERCHANT") or iUnitType == gc.getInfoTypeForString("UNIT_CARAVAN"):
				iSum *= 1.25
		return int(iSum)


def calcBonusProfit(pCityFrom, pCityTo, iBonus, pUnit):
		return _calcBonusProfit(pCityFrom, pCityTo, iBonus, pUnit.getOwner(), pUnit.getUnitType())

# PAE 7.21: ohne Einheit nutzbar (KI-Routenwahl vor dem Bau eines Haendlers)
def _calcBonusProfit(pCityFrom, pCityTo, iBonus, iMerchant, iUnitType):
		(iBase, iPremium, bMissing) = calcBonusProfitParts(pCityFrom, pCityTo, iBonus, iMerchant, iUnitType)
		if bMissing:
				return iBase + iPremium
		return iBase

# PAE 7.24: Profit aufgeteilt in Basisprofit und Praemie, mit echtem Einkaufspreis
# Praemie gibt es nur, wenn die Zielstadt die Ware bei der Lieferung nicht hat
# bMissing: Ware fehlt der Zielstadt derzeit
def calcBonusProfitParts(pCityFrom, pCityTo, iBonus, iMerchant, iUnitType):
		if iBonus == -1:
				return (0, 0, False)
		# Kauf und Verkauf in der gleichen Stadt
		if pCityTo.getOwner() == pCityFrom.getOwner() and pCityTo.getID() == pCityFrom.getID():
				return (0, 0, False)
		iPrice = _calculateBonusBuyingPrice(iBonus, iMerchant, pCityFrom.getOwner(), pCityFrom.plot())
		iDistance = plotDistance(pCityFrom.getX(), pCityFrom.getY(), pCityTo.getX(), pCityTo.getY()) - 1
		iBase = _calcSellingValue(pCityTo, iBonus, iDistance, iMerchant, iUnitType, False)
		iPremium = _calcSellingValue(pCityTo, iBonus, iDistance, iMerchant, iUnitType, True) - iBase
		return (iBase - iPrice, iPremium, not pCityTo.hasBonus(iBonus))

# PAE 7.24: Basisprofit und Praemie einer Route, iBonus1 von Stadt 1 nach 2, iBonus2 zurueck
# iState: 0 = keine Praemie derzeit, 1 = nur fuer eine Ware, 2 = fuer alle Waren
def calcRouteProfit(pCity1, pCity2, iBonus1, iBonus2, pUnit):
		iBase = 0
		iPremium = 0
		iGoods = 0
		iMissing = 0
		for (pFrom, pTo, iBonus) in ((pCity1, pCity2, iBonus1), (pCity2, pCity1, iBonus2)):
				if iBonus == -1:
						continue
				(iLoopBase, iLoopPremium, bMissing) = calcBonusProfitParts(pFrom, pTo, iBonus, pUnit.getOwner(), pUnit.getUnitType())
				iBase += iLoopBase
				iPremium += iLoopPremium
				iGoods += 1
				if bMissing:
						iMissing += 1
		iState = 0
		if iMissing > 0:
				iState = 1
				if iMissing == iGoods:
						iState = 2
		return (iBase, iPremium, iState)

# PAE 7.24: Text der Praemie, leer ohne Ware
def getPremiumText(iPremium):
		if iPremium <= 0:
				return u""
		return CyTranslator().getText("TXT_KEY_TRADE_ADVISOR_PREMIUM", (iPremium,))

# PAE 7.11e: Importierte Ware
def checkBonusImport(pCity, iBonus, iBasisValue):
		if not pCity.isNone():
			lGoods1 = getCitySaleableGoods(pCity, -1)
			lGoodsX = getCitySaleableGoodsAll(pCity)
			lGoods2 = list(set(lGoodsX) - set(lGoods1))
			if iBonus in lGoods2: iBasisValue *= 2
		return iBasisValue
# --- End of price stuff (trade) ---


# --- Automated trade routes (popups for HI) ---

# Erzeugt Popup fuer Erstellung einer automatisierten Handelsroute, wird insgesamt sechsmal pro Route aufgerufen:
# Civ waehlen => Stadt waehlen => Bonus waehlen => Civ waehlen => Stadt waehlen => Bonus waehlen
# iType = 1, 2, ...., 6 gibt an, an welcher Stelle im Prozess man gerade ist (1: erste Civ waehlen, ..., 6: zweiten Bonus waehlen)
# iData1/2: Ggf. noetige, zusaetzliche Informationen
# PAE 7.24: Option 2 am Popup = Karte bleibt bedienbar, siehe CvDLLButtonPopup::launchPythonPopup
# Deshalb kann sich die Liste bis zum Klick aendern, Flags speichert ihre Pruefsumme
def getRouteListCheck(pUnit, iType, lIDs):
		lValues = [iType] + lIDs
		# erster Button ist die Stadt, in der die Einheit steht
		if iType == 1:
				lValues += [pUnit.getX(), pUnit.getY()]
		iCheck = 1
		for iValue in lValues:
				iCheck = (iCheck * 31 + int(iValue) + 7) % 1000003
		return iCheck


# PAE 7.24: Waren in der Reihenfolge der Buttons
def getRouteGoods(pCity):
		lGoods1 = getCitySaleableGoods(pCity, -1)
		return lGoods1 + list(set(getCitySaleableGoodsAll(pCity)) - set(lGoods1))


def doPopupAutomatedTradeRoute(pUnit, iType, iData1, iData2):
		iUnitOwner = pUnit.getOwner()

		# Dies soll doppelte Popups in PB-Spielen vermeiden.
		if iUnitOwner != gc.getGame().getActivePlayer():
				return

		# Nation auswählen, 1 = erste Nation, 4 = zweite Nation
		# Choose civilization 1 (iType == 1) or civilization 2 (iType == 4)
		if iType == 1 or iType == 4:
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				if iType == 1:
						popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_CHOOSE_CIV_1", ("", )))
				else:
						popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_CHOOSE_CIV_2", ("", )))
				popupInfo.setOnClickedPythonCallback("popupTradeRouteChooseCiv")
				popupInfo.setData1(iUnitOwner)
				popupInfo.setData2(pUnit.getID())
				popupInfo.setData3(iType == 1)

				iBonus = int(CvUtil.getScriptData(pUnit, ["autB1"], -1))

				# Erster Button type 1: Diese Stadt oder Abbrechen (damit Button Anzahl in ScreenInterface stimmt)
				if iType == 1:
						if pUnit.plot().isCity():
								sText = CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_5", (pUnit.plot().getPlotCity().getName(),))
								popupInfo.addPythonButton(sText, PAE_City.getCityStatus(pUnit.plot().getPlotCity(), 0, 0, True))
						# else:
						#  popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")
				# Erster Button type 4: Unsere CIV oder zu Schritt 1
				else:
						#iX = int(CvUtil.getScriptData(pUnit, ["autX1"], -1))
						#iY = int(CvUtil.getScriptData(pUnit, ["autY1"], -1))
						# if CyMap().plot(iX, iY).getPlotCity().getOwner() != pUnit.getOwner():
						#sText = CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_6", (gc.getPlayer(pUnit.getOwner()).getCivilizationDescription(0),))
						#if not gc.getPlayer(pUnit.getOwner()).hasBonus(iBonus): sText += u" %c" % (CyGame().getSymbolID(FontSymbols.HAPPY_CHAR))
						#popupInfo.addPythonButton(sText, gc.getCivilizationInfo(gc.getPlayer(pUnit.getOwner()).getCivilizationType()).getButton())
						# else:
						popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_BACK_STEP_1", ()), "Art/Interface/Buttons/Actions/Cancel.dds")

				# weitere Buttons (CIVs)
				lCivs = getPossibleTradeCivs(iUnitOwner)
				for iPlayer in lCivs:
						pPlayer = gc.getPlayer(iPlayer)
						if iPlayer == iUnitOwner:
								sText = CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_6", (gc.getPlayer(pUnit.getOwner()).getCivilizationDescription(0),))
						else:
								sText = pPlayer.getCivilizationDescription(0)
						if iType == 1:
								sText += u" (%s)" % pPlayer.getName()
						else:
								if iBonus != -1:
										if pPlayer.hasBonus(iBonus):
												sText += u" %c (%s %c)" % (CyGame().getSymbolID(FontSymbols.POWER_CHAR) + 6, CyTranslator().getText("TXT_KEY_CIV_HABEN_BEREITS", ()), gc.getBonusInfo(iBonus).getChar())
										else:
												sText += u" %c" % (CyGame().getSymbolID(FontSymbols.HAPPY_CHAR))
						sButton = gc.getCivilizationInfo(pPlayer.getCivilizationType()).getButton()
						popupInfo.addPythonButton(sText, sButton)

				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")
				popupInfo.setFlags(getRouteListCheck(pUnit, iType, lCivs))
				popupInfo.setOption2(True)
				popupInfo.addPopup(iUnitOwner)

		# Stadt auswählen: 2 = erste Stadt, 5 = zweite Stadt
		# Choose city 1 (iType == 2) or city 2 (iType == 5)
		elif iType == 2 or iType == 5:
				iCityOwner = iData1
				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_CHOOSE_CITY", ()))
				if iType == 2:
						popupInfo.setOnClickedPythonCallback("popupTradeRouteChooseCity1")
						iStep = 1
				else:
						popupInfo.setOnClickedPythonCallback("popupTradeRouteChooseCity2")
						iStep = 2
				popupInfo.setData1(iUnitOwner)
				popupInfo.setData2(pUnit.getID())
				popupInfo.setData3(iCityOwner)
				lCities = getPossibleTradeCitiesForCiv(pUnit, iCityOwner, iStep)
				#sButton = ",Art/Interface/Buttons/Actions/FoundCity.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,1,4"
				for pCity in lCities:
						sText = pCity.getName()
						sButton = PAE_City.getCityStatus(pCity, 0, 0, True)
						if pCity.isCapital():
								sText += CyTranslator().getText(" [ICON_STAR]", ())
						elif pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_PROVINZPALAST")):
								sText += CyTranslator().getText(" [ICON_SILVER_STAR]", ())
						if iType == 5:
								iX = int(CvUtil.getScriptData(pUnit, ["autX1"], -1))
								iY = int(CvUtil.getScriptData(pUnit, ["autY1"], -1))
								if gc.getMap().plot(iX, iY).isCity():
										iBonus = int(CvUtil.getScriptData(pUnit, ["autB1"], -1))
										(iPrice, iPremium, iState) = calcRouteProfit(gc.getMap().plot(iX, iY).getPlotCity(), pCity, iBonus, -1, pUnit)
								else:
										iPrice = calculateBonusSellingPrice(pUnit, pCity, 1)
										iPremium = 0
										if iPrice == -1:
												iPrice = 0
								sText += u"  "
								if iPrice > 0:
									sText += u"+"
								sText += str(iPrice) + CyTranslator().getText("[ICON_GOLD]", ())
								# PAE 7.24: Praemie getrennt anzeigen
								if iPremium > 0:
									sText += u", " + getPremiumText(iPremium)
								iDistance = max(1, int((plotDistance(iX, iY, pCity.getX(), pCity.getY()) - 1) / pUnit.baseMoves()))
								sText += u", %d%c" % (iDistance, CyGame().getSymbolID(FontSymbols.MOVES_CHAR))
						popupInfo.addPythonButton(sText, sButton)
				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")
				popupInfo.setFlags(getRouteListCheck(pUnit, iType, [pCity.getID() for pCity in lCities]))
				popupInfo.setOption2(True)
				popupInfo.addPopup(iUnitOwner)

		# Bonus auswählen: 3 = erste Stadt, 6 = zweite Stadt
		# Choose bonus to buy in selected city.
		elif iType == 3 or iType == 6:
				pCity = gc.getPlayer(iData1).getCity(iData2)
				sCityName = pCity.getName()
				lGoods1 = getCitySaleableGoods(pCity, -1)
				# PAE 7.11e: Alle Waren der Stadt aus dem Handelsnetz
				lGoodsAll = getCitySaleableGoodsAll(pCity)

				lGoods2 = []
				#for e in lGoodsAll:
				#	if e not in lGoods1:
				#		lGoods2.append(e)
				lGoods2 = list(set(lGoodsAll) - set(lGoods1))
				#lGoods2 = [x for x in lGoodsAll if x not in lGoods1]

				lGoods = lGoods1 + lGoods2
				lGoods.append(-1)

				popupInfo = CyPopupInfo()
				popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
				popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_CHOOSE_BONUS", (sCityName, )))
				popupInfo.setOnClickedPythonCallback("popupTradeRouteChooseBonus")
				popupInfo.setData1(iUnitOwner)
				popupInfo.setData2(pUnit.getID())
				popupInfo.setData3(iType == 3)

				iBonus = -1
				if iType == 6:
						iBonus = int(CvUtil.getScriptData(pUnit, ["autB1"], -1))
						iX1 = int(CvUtil.getScriptData(pUnit, ["autX1"], -1))
						iY1 = int(CvUtil.getScriptData(pUnit, ["autY1"], -1))
						pCityPlot1 = CyMap().plot(iX1, iY1)

				for eBonus in lGoods:
						# bis PAE 7.11d: if eBonus != -1:
						if eBonus != -1:
								sBonusDesc = gc.getBonusInfo(eBonus).getDescription()
								iPrice = _calculateBonusBuyingPrice(eBonus, iUnitOwner, iData1, pCity.plot())
								sText = u""

								if eBonus in lGoods2: sText += CyTranslator().getText("[ICON_TRADE]", ())

								# Erste Stadt, eigene Stadt => keine Vergleich-CIV => keine Anzeige, wer das Bonusgut hat oder nicht hat
								if iType == 3 and iData1 == iUnitOwner:
										sText += sBonusDesc + u" (-" + str(iPrice) + CyTranslator().getText("[ICON_GOLD])", ())
								else:
										if iData1 != iUnitOwner:
												iBonusOwned = gc.getPlayer(iUnitOwner).getNumAvailableBonuses(eBonus)
												#sText += CyTranslator().getText("TXT_KEY_BUY_BONUS", (sBonusDesc, iPrice, iBonusOwned))
										else:
											if iType == 6:
												iBonusOwned = gc.getPlayer(pCityPlot1.getOwner()).getNumAvailableBonuses(eBonus)
											else:
												iBonusOwned = gc.getPlayer(pCity.getOwner()).getNumAvailableBonuses(eBonus)
											#sText += CyTranslator().getText("TXT_KEY_BUY_BONUS2", (sBonusDesc, iPrice, iBonusOwned))

										if iType == 6:

												# Profite auswerten
												(iProfit, iPremium, iState) = calcRouteProfit(pCityPlot1.getPlotCity(), pCity, iBonus, eBonus, pUnit)
												# Test
												#sText += u"%d %d " % (iProfit, iPremium)

												# Anzeige mit Profit des Handels (Bonus1<->Bonus2)
												if iData1 != iUnitOwner:
														sText += CyTranslator().getText("TXT_KEY_BUY_BONUS_SELL", (sBonusDesc, iPrice, iBonusOwned, iProfit))
												else:
														sText += CyTranslator().getText("TXT_KEY_BUY_BONUS2_SELL", (sBonusDesc, iPrice, iBonusOwned, iProfit))
												if iPremium > 0:
														sText += u" " + getPremiumText(iPremium)

										else:
												if iData1 != iUnitOwner:
														sText += CyTranslator().getText("TXT_KEY_BUY_BONUS", (sBonusDesc, iPrice, iBonusOwned))
												else:
														sText += CyTranslator().getText("TXT_KEY_BUY_BONUS2", (sBonusDesc, iPrice, iBonusOwned))

										if iBonusOwned == 0:
												sText += u" " + CyTranslator().getText("[ICON_HAPPY]", ())

								sButton = gc.getBonusInfo(eBonus).getButton()
								popupInfo.addPythonButton(sText, sButton)
						else:
								sText = CyTranslator().getText("TXT_KEY_NO_BONUS", ())
								if iType == 6:
										# Profit auswerten
										(iProfit, iPremium, iState) = calcRouteProfit(pCityPlot1.getPlotCity(), pCity, iBonus, -1, pUnit)
										sText += u" (" + CyTranslator().getText("TXT_KEY_TRADE_ADVISOR_INFO4", (iProfit,)) + u") " + getPremiumText(iPremium)
								sButton = "Art/Interface/Buttons/Techs/button_x.dds"
								popupInfo.addPythonButton(sText, sButton)

				# 7.22: keine Ware und am Ziel aufwachen, Liste in CvScreensInterface.popupTradeRouteChooseBonus
				if iType == 6:
						sText = CyTranslator().getText("TXT_KEY_NO_BONUS_WAKE", ())
						(iProfit, iPremium, iState) = calcRouteProfit(pCityPlot1.getPlotCity(), pCity, iBonus, -1, pUnit)
						sText += u" (" + CyTranslator().getText("TXT_KEY_TRADE_ADVISOR_INFO4", (iProfit,)) + u") " + getPremiumText(iPremium)
						popupInfo.addPythonButton(sText, "Art/Interface/Buttons/Actions/Wake.dds")

				popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "Art/Interface/Buttons/Actions/Cancel.dds")
				popupInfo.setFlags(getRouteListCheck(pUnit, iType, getRouteGoods(pCity)))
				popupInfo.setOption2(True)
				popupInfo.addPopup(iUnitOwner)
# --- End of automated trade routes for HI ---

# --- Helper functions ---


def getCitySaleableGoods(pCity, iBuyer):
		""" Returns a list of the tradeable bonuses within pCity's range (radius of 2) + bonuses from buildings (bronze etc.). Only goods within the team's culture are considered.
										if iBuyer != -1: Bonuses the buying player cannot afford (not enough money) are excluded
		"""
		if pCity is None or pCity.isNone():
				return []
		iCityOwnerTeam = pCity.getTeam()
		iCityOwner = pCity.getOwner()
		# pCityOwner = gc.getPlayer(iCityOwner)
		if iBuyer != -1:
				iMaxPrice = gc.getPlayer(iBuyer).getGold()

		lGoods = []
		iX = pCity.getX()
		iY = pCity.getY()
		for x in range(5):  # check plots
				for y in range(5):
						if x == 0 and y == 0 or x == 4 and y == 0 or x == 4 and y == 0 or x == 4 and y == 4:
								continue
						pLoopPlot = gc.getMap().plot(iX + x - 2, iY + y - 2)
						if pLoopPlot and not pLoopPlot.isNone():
								if pLoopPlot.getTeam() != iCityOwnerTeam:
										continue
								# plot needs to have suitable improvement and city needs to have access to bonus (=> connection via trade route (road))
								eBonus = pLoopPlot.getBonusType(iCityOwnerTeam)
								eImprovement = pLoopPlot.getImprovementType()
								if eBonus != -1 and eBonus not in lGoods and eBonus not in L.LBonusUntradeable:
										# if CvUtil.hasBonusIgnoreFreeBonuses(pCity, eBonus):
										if pLoopPlot.isCity() or eImprovement != -1 and gc.getImprovementInfo(eImprovement).isImprovementBonusMakesValid(eBonus):
												#if iBuyer == -1 or _calculateBonusBuyingPrice(eBonus, iBuyer, iCityOwner, pCity.plot()) <= iMaxPrice:  # Max price
												lGoods.append(eBonus)

		iMaxNumBuildings = gc.getNumBuildingInfos()
		for iBuilding in range(iMaxNumBuildings):  # check buildings
				if pCity.isHasBuilding(iBuilding):
						eBonus = gc.getBuildingInfo(iBuilding).getFreeBonus()
						if eBonus != -1 and eBonus not in lGoods and eBonus not in L.LBonusUntradeable:  # and CvUtil.hasBonusIgnoreFreeBonuses(pCity, eBonus):
								#if iBuyer == -1 or _calculateBonusBuyingPrice(eBonus, iBuyer, iCityOwner, pCity.plot()) <= iMaxPrice:  # Max price
								lGoods.append(eBonus)
		return lGoods

# Returns list of civs iPlayer can trade with (has met and peace with). List always includes iPlayer himself.

def getCitySaleableGoodsAll(pCity):
		lGoods = []
		iNumBonuses = gc.getNumBonusInfos()
		for eBonus in range(iNumBonuses):
			if pCity.hasBonus(eBonus) and eBonus not in L.LBonusUntradeable:
				lGoods.append(eBonus)
		return lGoods

def getPossibleTradeCivs(iPlayer):
		pTeam = gc.getTeam(gc.getPlayer(iPlayer).getTeam())
		lCivList = []
		for iCiv in range(gc.getMAX_PLAYERS()):
				if gc.getPlayer(iCiv).isAlive():
						iCivTeam = gc.getPlayer(iCiv).getTeam()
						if iPlayer == iCiv or pTeam.isHasMet(iCivTeam) and pTeam.isOpenBorders(iCivTeam) and not pTeam.isAtWar(iCivTeam):
								lCivList.append(iCiv)
		return lCivList

# Returns list of cities which 1. belong to iCityOwner and 2. are visible to UnitOwner


def getPossibleTradeCitiesForCiv(pUnit, iCityOwner, iStep):
		iArea = pUnit.plot().getArea()
		bWater = pUnit.getDomainType() == DomainTypes.DOMAIN_SEA
		iTeam1 = gc.getPlayer(pUnit.getOwner()).getTeam()
		pPlayer2 = gc.getPlayer(iCityOwner)

		if iStep == 2:
				# Choice of the second city
				# We can't choose the same city as the first
				iX = int(CvUtil.getScriptData(pUnit, ["autX1"], -1))
				iY = int(CvUtil.getScriptData(pUnit, ["autY1"], -1))
		else:
				iX = -1
				iY = -1
				
		# PAE VII: bei Schiffen, Wasserfeld AREA checken, weil das Schiff in einer Hafenstadt steht (Land)
		# und sonst jede Hafenstadt in der area angefahren werden kann, auch Binnenhafenstädte
		# PAE 7.24 Furt auslassen, sie zaehlt fuer Gebiete als Land
		iFord = gc.getInfoTypeForString("TERRAIN_RIVER_FORD")
		iWaterArea = -1
		if bWater:
				iTmpX = pUnit.getX()
				iTmpY = pUnit.getY()
				for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
						loopPlot = plotDirection(iTmpX, iTmpY, DirectionTypes(iI))
						if loopPlot and not loopPlot.isNone():
										if loopPlot.isWater() and loopPlot.getTerrainType() != iFord:
												iWaterArea = loopPlot.getArea()
												break

		lCityList = []
		(loopCity, pIter) = pPlayer2.firstCity(False)
		while loopCity:
				if not loopCity.isNone() and loopCity.getOwner() == iCityOwner:  # only valid cities
						if loopCity.getX() != iX or loopCity.getY() != iY:
								if loopCity.isRevealed(iTeam1, 0):

										if not bWater and loopCity.plot().getArea() == iArea:
												lCityList.append(loopCity)

										elif bWater and isShipPlot(loopCity.plot()):
												# PAE VII
												bSameArea = False
												iTmpX = loopCity.getX()
												iTmpY = loopCity.getY()
												for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
														loopPlot = plotDirection(iTmpX, iTmpY, DirectionTypes(iI))
														if loopPlot and not loopPlot.isNone():
																if loopPlot.isWater() and loopPlot.getTerrainType() != iFord:
																		if loopPlot.getArea() == iWaterArea:
																				bSameArea = True
																				break
												# PAE 7.23: Staedte trennen Wasser-Areas, Schiffe fahren aber durch, deshalb sonst Pfad pruefen
												if bSameArea or pUnit.atPlot(loopCity.plot()) or pUnit.generatePath(loopCity.plot(), 0, False, None):
														lCityList.append(loopCity)

				(loopCity, pIter) = pPlayer2.nextCity(pIter, False)
		return lCityList


# --- AI and automated trade routes ---

# Lets pUnit shuttle between two cities (defined by UnitScriptData). Used by AI and by HI (automated trade routes).
def doAutomateMerchant(pUnit):
		# DEBUG
		#iHumanPlayer = gc.getGame().getActivePlayer()
		iUnitTeam = gc.getPlayer(pUnit.getOwner()).getTeam()
		pUnitTeam = gc.getTeam(iUnitTeam)
		#CyInterface().addMessage(iHumanPlayer, True, 10, "Player: " + str(pUnit.getOwner()) + " Unit-ID: " + str(pUnit.getID()), None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
		#if pUnit.getOwner() == iHumanPlayer:
		#	CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is active", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
		bTradeRouteActive = int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0))
		if bTradeRouteActive:  # and pUnit.getGroup().getLengthMissionQueue() == 0:

				iPlayer = pUnit.getOwner()
				pUnitPlot = pUnit.plot()
				# pUnit.getGroup().clearMissionQueue()

				#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit autLTC: " + str(CvUtil.getScriptData(pUnit, ["autLTC"], -1)), None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)

				# Verhindern, dass mehrmals pro Runden geprueft wird, um Rundenzeit zu sparen
				# Z.B. bei bedrohten Einheiten ruft Civ die Funktion sonst 100 Mal auf, weiss nicht wieso...
				#iTurn = gc.getGame().getGameTurn()
				#iLastTurnChecked = CvUtil.getScriptData(pUnit, ["autLTC"], -1)
				#if iLastTurnChecked >= iTurn: # and not pUnit.isHuman():
				#	return False
				#else:
				#	CvUtil.addScriptData(pUnit, "autLTC", iTurn)

				eStoredBonus = CvUtil.getScriptData(pUnit, ["b"], -1)

				# PAE 7.22: KI kauft Begleitschutz (wie Knopf 762), wenn Ware geladen ist und es Barbarenstaedte gibt (doMerchantRobbery)
				if eStoredBonus != -1 and pUnit.getDomainType() == DomainTypes.DOMAIN_LAND and not gc.getPlayer(iPlayer).isHuman():
						iPromo = gc.getInfoTypeForString("PROMOTION_SCHUTZ")
						if iPromo != -1 and not pUnit.isHasPromotion(iPromo) and gc.getPlayer(gc.getBARBARIAN_PLAYER()).getNumCities() > 0:
								pOwner = gc.getPlayer(iPlayer)
								iCost = 20
								if pOwner.isCivic(gc.getInfoTypeForString("CIVIC_SOELDNERTUM")):
										iCost = 15
								if pOwner.getGold() >= iCost + 100:
										pOwner.changeGold(-iCost)
										pUnit.setHasPromotion(iPromo, True)

				iX1 = CvUtil.getScriptData(pUnit, ["autX1"], -1)
				iY1 = CvUtil.getScriptData(pUnit, ["autY1"], -1)
				iX2 = CvUtil.getScriptData(pUnit, ["autX2"], -1)
				iY2 = CvUtil.getScriptData(pUnit, ["autY2"], -1)
				iFromX = CvUtil.getScriptData(pUnit, ["x"], -1) # bonus from city
				iFromY = CvUtil.getScriptData(pUnit, ["y"], -1) # bonus from city
				eBonus1 = CvUtil.getScriptData(pUnit, ["autB1"], -1)  # bonus bought in city 1
				eBonus2 = CvUtil.getScriptData(pUnit, ["autB2"], -1)  # bonus bought in city 2
				pCityPlot1 = CyMap().plot(iX1, iY1)
				pCityPlot2 = CyMap().plot(iX2, iY2)
				pCity1 = pCityPlot1.getPlotCity()
				pCity2 = pCityPlot2.getPlotCity()

				# if iPlayer == 8:
				#	txt = u"Player: %d | Bonus: %d, (x1:%d|y1:%d|b:%d) -> (x2:%d|y2:%d|b:%d) autLTC:%d" % (iPlayer,eStoredBonus,iX1,iY1,eBonus1,iX2,iY2,eBonus2,iLastTurnChecked)
				#	CyInterface().addMessage(iHumanPlayer, True, 10, txt, None, 2, pUnit.getButton(), ColorTypes(10), pUnit.getX(), pUnit.getY(), True, True)

				bWar = False
				bOpenBorders = True
				# Stadt 1
				if not pCity1.isNone():
						# PAE VII: Team Check for MP Team games
						iCityTeam = gc.getPlayer(pCity1.getOwner()).getTeam()
						if pCity1.getOwner() != pUnit.getOwner(): # and iCityTeam != iUnitTeam:
								# Krieg
								if pUnitTeam.isAtWar(iCityTeam):
										bWar = True
								# Durchreiserecht
								if not pUnitTeam.isOpenBorders(iCityTeam):
										bOpenBorders = False
				# Stadt 2
				if not pCity2.isNone():
						# PAE VII: Team Check for MP Team games
						iCityTeam = gc.getPlayer(pCity2.getOwner()).getTeam()
						if pCity2.getOwner() != pUnit.getOwner(): # and iCityTeam != iUnitTeam:
								# Krieg
								if pUnitTeam.isAtWar(iCityTeam):
										bWar = True
								# Durchreiserecht
								if not pUnitTeam.isOpenBorders(iCityTeam):
										bOpenBorders = False

				# PAE: Schiff mit Inlandsstadt in der Route oder 3 Runden ohne Bewegung (Ziel unerreichbar) -> Route ungueltig
				bUnreachable = False
				if pUnit.getDomainType() == DomainTypes.DOMAIN_SEA:
						if (not pCity1.isNone() and not isShipPlot(pCityPlot1)) or (not pCity2.isNone() and not isShipPlot(pCityPlot2)):
								bUnreachable = True
				if CvUtil.getScriptData(pUnit, ["autS"], 0) >= 3:
						bUnreachable = True

				if pCity1 is None or pCity1.isNone() or pCity2 is None or pCity2.isNone() or bWar or not bOpenBorders or bUnreachable:
						# delete invalid trade route
						CvUtil.removeScriptData(pUnit, "autA")
						CvUtil.removeScriptData(pUnit, "autLTC")
						CvUtil.removeScriptData(pUnit, "autX1")
						CvUtil.removeScriptData(pUnit, "autY1")
						CvUtil.removeScriptData(pUnit, "autX2")
						CvUtil.removeScriptData(pUnit, "autY2")
						CvUtil.removeScriptData(pUnit, "autB1")
						CvUtil.removeScriptData(pUnit, "autB2")
						CvUtil.removeScriptData(pUnit, "x")
						CvUtil.removeScriptData(pUnit, "y")
						CvUtil.removeScriptData(pUnit, "originCiv")
						CvUtil.removeScriptData(pUnit, "autS")
						CvUtil.removeScriptData(pUnit, "autW")
						CvUtil.removeScriptData(pUnit, "autH")

						# Messages
						if pUnit.isHuman():
								# Message: Eure Handelsstadt verbietet Durchreiserecht
								if not bOpenBorders:
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_4", ()))
										popupInfo.addPopup(iPlayer)
								# Message: Eure Handelsstadt wurde dem Erdboden gleich gemacht
								elif bWar:
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_1", ()))
										popupInfo.addPopup(iPlayer)

						return False

				# Unit steht in einer Handelsstadt
				if pUnit.atPlot(pCityPlot1) or pUnit.atPlot(pCityPlot2):
						if pUnit.atPlot(pCityPlot1):
								pCurrentCity = pCity1
								pNewCity = pCity2
								eBonusBuy = eBonus1
								eBonusSell = eBonus2
						elif pUnit.atPlot(pCityPlot2):
								pCurrentCity = pCity2
								pNewCity = pCity1
								eBonusBuy = eBonus2
								eBonusSell = eBonus1

						#if iPlayer == iHumanPlayer:
						#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is in City", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)

						bOriginalCity = False
						if pCurrentCity.getX() == iFromX and pCurrentCity.getY() == iFromY:
							bOriginalCity = True

						# 7.22: am Ziel aufwachen, Ware verkaufen, Route bleibt gespeichert
						if int(CvUtil.getScriptData(pUnit, ["autW"], 0)) and pUnit.atPlot(pCityPlot2) and iFromX == iX1 and iFromY == iY1:
								if eStoredBonus != -1:
										doSellBonus(pUnit, pCurrentCity)
								# Ankunft merken, damit Fortsetzen nicht erneut aufweckt
								CvUtil.addScriptData(pUnit, "x", iX2)
								CvUtil.addScriptData(pUnit, "y", iY2)
								doWakeMerchant(pUnit, pCurrentCity)
								return False

						#if eStoredBonus != -1:
						if not bOriginalCity and eStoredBonus != -1:
								doSellBonus(pUnit, pCurrentCity)
								eStoredBonus = -1
								# PAE 7.12e
								if eBonusBuy != -1:
									doBuyBonus(pUnit, eBonusBuy, pCurrentCity.getOwner())
								#if iPlayer == iHumanPlayer:
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit sold bonus in city", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
								PAE_Unit.doGoToNextUnit(pUnit)
								return

						# HI: if player does not have enough money, trade route is cancelled
						# AI: if AI does not have enough money, AI buys bonus nonetheless (causes no known errors)
						# doBuyBonus doesn't work this way. AIs traderoute will be deactivated as well.
						if pUnit.isHuman():
								iBuyer = iPlayer
						else:
								iBuyer = -1
						lCitySaleableGoods = getCitySaleableGoods(pCurrentCity, iBuyer)
						lCitySaleableGoods2 = getCitySaleableGoodsAll(pCurrentCity)


						if eBonusBuy == -1:
								CvUtil.addScriptData(pUnit, "x", pUnit.getX())
								CvUtil.addScriptData(pUnit, "y", pUnit.getY())
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Mission eBonusBuy == -1 ", None, 2, None, ColorTypes(7), 0, 0, False, False)
								_pushMerchantMove(pUnit, pNewCity)

						# Wenn bereits die Ware aus dieser Stadt geladen ist
						elif bOriginalCity and eStoredBonus != -1:
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Mission eBonusBuy == eStoredBonus | going to " + pNewCity.getName(), None, 2, None, ColorTypes(7), 0, 0, False, False)
								_pushMerchantMove(pUnit, pNewCity)

						elif eBonusBuy in lCitySaleableGoods + lCitySaleableGoods2 and eStoredBonus == -1:
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Mission eBonusBuy in lCitySaleable ", None, 2, None, ColorTypes(7), 0, 0, False, False)
								#if not bOriginalCity or eStoredBonus == -1:
								# if not already acquired / Wenn Bonus nicht bereits gekauft wurde
								# if not pUnit.hasMoved():
								doBuyBonus(pUnit, eBonusBuy, pCurrentCity.getOwner())
								#pUnit.finishMoves()
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Mission eBonusBuy MOVE to new city ", None, 2, None, ColorTypes(7), 0, 0, False, False)
								#if pUnit.canMove():
								_pushMerchantMove(pUnit, pNewCity)

						else:
								# bonus is no longer available (or player does not have enough money) => cancel automated trade route
								CvUtil.addScriptData(pUnit, "autA", 0)  # deactivate route

								# Messages:
								if pUnit.isHuman() and iBuyer != -1:
										if _calculateBonusBuyingPrice(eBonusBuy, iBuyer, pCurrentCity.getOwner(), pUnit.plot()) > gc.getPlayer(iBuyer).getGold():
												popupInfo = CyPopupInfo()
												popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
												popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_2", (gc.getBonusInfo(eBonusBuy).getDescription(), pCurrentCity.getName())))
												popupInfo.addPopup(iPlayer)
										elif eBonusBuy not in lCitySaleableGoods + lCitySaleableGoods2:
												popupInfo = CyPopupInfo()
												popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
												popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_INFO_3", (gc.getBonusInfo(eBonusBuy).getDescription(), pCurrentCity.getName())))
												popupInfo.addPopup(iPlayer)

								#CyInterface().addMessage(iHumanPlayer, True, 10, "doAutomateMerchant False: Bonus no longer available", None, 2, None, ColorTypes(7), 0, 0, False, False)
								return False

				else:
						# unit is anywhere
						# if iPlayer == 8:
						#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is anywhere", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
						# iFlags = 1: MOVE_THROUGH_ENEMY
						if iFromX == iX1 and iFromY == iY1:
								pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, iX2, iY2, 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								# if iPlayer == 8:
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is anywhere: eStoredBonus == eBonus1", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
						elif iFromX == iX2 and iFromY == iY2:
								# VOID pushMission (MissionType eMission, INT iData1, INT iData2, INT iFlags, BOOL bAppend, BOOL bManual, MissionAIType eMissionAI, CyPlot pMissionAIPlot, CyUnit pMissionAIUnit)
								pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, iX1, iY1, 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								# if iPlayer == 8:
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is anywhere: eStoredBonus == eBonus2", None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
						else:
								# auch wenn eBonus = -1
								#iDistance1 = CyMap().calculatePathDistance(pUnitPlot, pCityPlot1)
								iDistance1 = plotDistance(pUnitPlot.getX(), pUnitPlot.getY(), pCityPlot1.getX(), pCityPlot1.getY()) - 1
								#iDistance2 = CyMap().calculatePathDistance(pUnitPlot, pCityPlot2)
								iDistance2 = plotDistance(pUnitPlot.getX(), pUnitPlot.getY(), pCityPlot2.getX(), pCityPlot2.getY()) - 1
								#CyInterface().addMessage(iHumanPlayer, True, 10, "Unit is anywhere: else: Distance1: "+str(iDistance1) + u" Distanz2: "+str(iDistance2), None, 2, None, ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
								if iDistance1 > iDistance2:
										pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, iX2, iY2, 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
								else:
										pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, iX1, iY1, 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)

				#CyInterface().addMessage(iHumanPlayer, True, 10, "doAutomateMerchant returns True ", None, 2, None, ColorTypes(6), 0, 0, False, False)
				return True

		#CyInterface().addMessage(iHumanPlayer, True, 10, "doAutomateMerchant returns False " + str(pUnit.getOwner()), None, 2, None, ColorTypes(7), 0, 0, False, False)
		return False

# 7.22: Weiterfahren zur naechsten Routenstadt, bei autH zuerst in der Stadt heilen
# Schlafen statt Heilen, damit die Einheit nach dem Heilen nicht nach Befehlen fragt
# isVictoryTest ruft doAutomateMerchant jede Runde, geheilt geht es dann weiter
def _pushMerchantMove(pUnit, pNewCity):
		if int(CvUtil.getScriptData(pUnit, ["autH"], 0)) and pUnit.isHurt() and pUnit.plot().isCity():
				pGroup = pUnit.getGroup()
				if pGroup.getActivityType() != ActivityTypes.ACTIVITY_SLEEP:
						pGroup.pushMission(MissionTypes.MISSION_SLEEP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
						if pUnit.isHuman():
								CyInterface().addMessage(pUnit.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_ROUTE_HEAL", (pUnit.getName(), pUnit.plot().getPlotCity().getName())),
												None, 2, pUnit.getButton(), ColorTypes(13), pUnit.getX(), pUnit.getY(), True, True)
				return
		pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pNewCity.getX(), pNewCity.getY(), 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)


# 7.22: Haendler am Ziel aufwecken, Route nur pausieren
def doWakeMerchant(pUnit, pCity):
		CvUtil.addScriptData(pUnit, "autA", 0)
		CvUtil.removeScriptData(pUnit, "autS")
		pUnit.getGroup().clearMissionQueue()
		iPlayer = pUnit.getOwner()
		if not pUnit.isHuman():
				return
		CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_ROUTE_WAKE", (pUnit.getName(), pCity.getName())),
						None, 2, pUnit.getButton(), ColorTypes(13), pUnit.getX(), pUnit.getY(), True, True)
		# Popup nur beim Besitzer, sonst doppelt in PB
		if iPlayer != gc.getGame().getActivePlayer():
				return
		popupInfo = CyPopupInfo()
		popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
		popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_WAKE", (pUnit.getName(), pCity.getName())))
		popupInfo.setOnClickedPythonCallback("popupTradeRouteWake")
		popupInfo.setData1(iPlayer)
		popupInfo.setData2(pUnit.getID())
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_TRADE_ROUTE_CONTINUE", ()), "Art/Interface/Buttons/Trade/button_trade_auto_start.dds")
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_CREATE_TRADE_ROUTE", ()), "Art/Interface/Buttons/Trade/button_trade_auto_start.dds")
		# PAE 7.24: Route loeschen statt Fortfahren
		popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_CANCEL_TRADE_ROUTE", ()), "Art/Interface/Buttons/Trade/button_trade_auto_stop.dds")
		popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
		popupInfo.setOption2(True)
		popupInfo.addPopup(iPlayer)


# PAE 7.24: Handelsroute ganz loeschen, Haendler meldet sich wieder im Einheitendurchlauf
def doDeleteTradeRoute(pUnit):
		for sKey in ("autA", "autLTC", "autX1", "autY1", "autX2", "autY2", "autB1", "autB2", "autS", "autW", "autH"):
				CvUtil.removeScriptData(pUnit, sKey)
		# Einkaufsort nur behalten, wenn noch Ware geladen ist
		if CvUtil.getScriptData(pUnit, ["b"], -1) == -1:
				for sKey in ("x", "y", "originCiv"):
						CvUtil.removeScriptData(pUnit, sKey)
		pGroup = pUnit.getGroup()
		pGroup.clearMissionQueue()
		pGroup.setActivityType(ActivityTypes.ACTIVITY_AWAKE)
		if pUnit.getOwner() == gc.getGame().getActivePlayer():
				CyInterface().setDirty(InterfaceDirtyBits.SelectionButtons_DIRTY_BIT, True)
				CyInterface().setDirty(InterfaceDirtyBits.InfoPane_DIRTY_BIT, True)


# Weist der Einheit eine moeglichst kurze Handelsroute zu, die moeglichst so verlaeuft, dass an beiden Stationen ein Luxusgut eingeladen wird


# PAE 7.21: KI-Handelsrouten nach Gewinn, Gefahr und Handelsstrasse
iAITradeMaxDistance = 15  # Wie weit die KI einen Haendler max. schickt
iAITradeMaxPerRoute = 2  # Haendler je gleicher Route
iAITradeMaxRoadBuilders = 2  # Haendler auf Routen ohne fertige Handelsstrasse
iAITradeMinProfit = 5  # Mindestgewinn fuer Hin- und Rueckweg zusammen
iAITradeStrategicBonus = 20  # Zuschlag fuer fehlende strategische Ressource in die eigene Stadt


def doAssignTradeRoute_AI(pUnit):
		iPlayer = pUnit.getOwner()
		pPlayer = gc.getPlayer(iPlayer)

		if pPlayer.getGold() < 50:
				return False

		bTradeRouteActive = int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0))
		if bTradeRouteActive:
				return False

		bWater = pUnit.getDomainType() == DomainTypes.DOMAIN_SEA
		lRoute = findTradeRoute_AI(iPlayer, pUnit.plot(), bWater, pUnit.getUnitType(), pUnit)
		# PAE 7.21: ohne lohnende Route kein Handel mehr ins Blaue
		if lRoute is None:
				return False
		pBestPlayerCity, pBestNeighborCity, eBonus1, eBonus2 = lRoute

		CvUtil.addScriptData(pUnit, "autX1", pBestPlayerCity.getX())
		CvUtil.addScriptData(pUnit, "autY1", pBestPlayerCity.getY())
		CvUtil.addScriptData(pUnit, "x", pBestPlayerCity.getX())
		CvUtil.addScriptData(pUnit, "y", pBestPlayerCity.getY())
		CvUtil.addScriptData(pUnit, "autX2", pBestNeighborCity.getX())
		CvUtil.addScriptData(pUnit, "autY2", pBestNeighborCity.getY())
		CvUtil.addScriptData(pUnit, "autB1", eBonus1)  # bonus bought in city 1, -1 = leer
		CvUtil.addScriptData(pUnit, "autB2", eBonus2)  # bonus bought in city 2, -1 = leer
		CvUtil.addScriptData(pUnit, "autA", 1)

		pUnit.getGroup().pushMission(MissionTypes.MISSION_MOVE_TO, pBestPlayerCity.getX(), pBestPlayerCity.getY(), 1, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
		return True


# PAE 7.24 Hafenstadt fuer Handelsschiffe, gleiche Regel wie CvPlot::canTrain in der DLL
# Fluss und Furt immer, See und Meer ab 4 Wasserfeldern
def isShipPlot(pPlot):
		lRiver = [gc.getInfoTypeForString("TERRAIN_RIVER"), gc.getInfoTypeForString("TERRAIN_RIVER_FORD")]
		for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
				loopPlot = plotDirection(pPlot.getX(), pPlot.getY(), DirectionTypes(iI))
				if loopPlot and not loopPlot.isNone() and loopPlot.isWater():
						if loopPlot.getTerrainType() in lRiver or loopPlot.area().getNumTiles() >= 4:
								return True
		return False


# PAE 7.24 Alle Felder, die ein Schiff dieses Typs von pStartPlot aus erreicht, als dict mit Schluessel x, y
# Regeln wie CvUnit::canMoveInto: Durchfahrt durch eigene und offene Staedte und Forts, kein Eis, Hochsee nur mit Tech oder in eigenen Grenzen
# Feindliche Einheiten zaehlen nicht, die ziehen wieder ab
def getShipReach_AI(iPlayer, pStartPlot, iUnitType):
		pMap = CyMap()
		iW = pMap.getGridWidth()
		iH = pMap.getGridHeight()
		bWrapX = pMap.isWrapX()
		bWrapY = pMap.isWrapY()
		iTeam = gc.getPlayer(iPlayer).getTeam()
		pTeam = gc.getTeam(iTeam)
		pUnitInfo = gc.getUnitInfo(iUnitType)
		eIce = gc.getInfoTypeForString("FEATURE_ICE")

		# gesperrte Gelaende
		lBlocked = []
		for iTerrain in range(gc.getNumTerrainInfos()):
				if pUnitInfo.getTerrainImpassable(iTerrain):
						iTech = pUnitInfo.getTerrainPassableTech(iTerrain)
						if iTech == -1 or not pTeam.isHasTech(iTech):
								lBlocked.append(iTerrain)

		# Spieler, durch deren Staedte und Forts das Schiff fahren darf
		lFriends = []
		for iLoopPlayer in range(gc.getMAX_PLAYERS()):
				pLoopPlayer = gc.getPlayer(iLoopPlayer)
				if pLoopPlayer.isAlive():
						iLoopTeam = pLoopPlayer.getTeam()
						if iLoopTeam == iTeam:
								lFriends.append(iLoopPlayer)
						elif not pTeam.isAtWar(iLoopTeam) and (pTeam.isOpenBorders(iLoopTeam) or gc.getTeam(iLoopTeam).isVassal(iTeam)):
								lFriends.append(iLoopPlayer)

		tStart = (pStartPlot.getX(), pStartPlot.getY())
		dReach = {tStart: 1}
		dWater = {tStart: pStartPlot.isWater()}
		dPass = {}
		lOpen = [tStart]
		while lOpen:
				(iX, iY) = lOpen.pop()
				for iDX in (-1, 0, 1):
						for iDY in (-1, 0, 1):
								iX2 = iX + iDX
								iY2 = iY + iDY
								if bWrapX:
										iX2 = iX2 % iW
								if bWrapY:
										iY2 = iY2 % iH
								if iX2 < 0 or iY2 < 0 or iX2 >= iW or iY2 >= iH:
										continue
								tPlot = (iX2, iY2)
								if tPlot in dReach:
										continue

								if tPlot not in dPass:
										loopPlot = pMap.plot(iX2, iY2)
										bWater = loopPlot.isWater()
										iOwner = loopPlot.getOwner()
										if loopPlot.isImpassable() or loopPlot.getFeatureType() == eIce:
												bPass = False
										elif bWater:
												bPass = loopPlot.getTerrainType() not in lBlocked or iOwner != -1 and gc.getPlayer(iOwner).getTeam() == iTeam
										else:
												bPass = False
												if iOwner in lFriends:
														iImp = loopPlot.getImprovementType()
														bPass = loopPlot.isCity() or iImp != -1 and gc.getImprovementInfo(iImp).isActsAsCity()
										dWater[tPlot] = bWater
										dPass[tPlot] = bPass
								if not dPass[tPlot]:
										continue

								# Schiffe fahren nicht schraeg zwischen zwei Landfeldern durch
								if iDX and iDY and dWater[(iX, iY)] and dWater[tPlot]:
										if not pMap.plot(iX, iY2).isWater() and not pMap.plot(iX2, iY).isWater():
												continue

								dReach[tPlot] = 1
								lOpen.append(tPlot)
		return dReach


# Sucht die beste Route zwischen einer eigenen und einer Nachbarstadt mit Durchreiserecht
# PAE 7.24 Schiffe nur zwischen Staedten, die von pStartPlot aus uebers Wasser erreichbar sind
# Wertung: Gewinn je Feld, fertige Handelsstrasse +50 %
# Ohne fertige Handelsstrasse nur wenige Haendler (Strassenbau), keine Gefahr am Weg
# Rueckgabe [pEigeneStadt, pNachbarstadt, eBonus1, eBonus2] oder None
def findTradeRoute_AI(iPlayer, pStartPlot, bWater, iUnitType, pIgnoreUnit=None):
		pPlayer = gc.getPlayer(iPlayer)
		pTeam = gc.getTeam(pPlayer.getTeam())

		# friedliche Nachbarn, nach Abstand der Hauptstadt, max. 5
		lNeighbors = []
		for iLoopPlayer in range(gc.getMAX_CIV_PLAYERS()):
				pLoopPlayer = gc.getPlayer(iLoopPlayer)
				if not pLoopPlayer.isAlive() or iLoopPlayer == iPlayer:
						continue
				iLoopTeam = pLoopPlayer.getTeam()
				if not pTeam.isHasMet(iLoopTeam) or not pTeam.isOpenBorders(iLoopTeam) or pTeam.isAtWar(iLoopTeam):
						continue
				pCapital = pLoopPlayer.getCapitalCity()
				if pCapital is None or pCapital.isNone():
						continue
				lNeighbors.append([plotDistance(pStartPlot.getX(), pStartPlot.getY(), pCapital.getX(), pCapital.getY()), iLoopPlayer])
		if not lNeighbors:
				return None
		lNeighbors.sort()
		lNeighbors = lNeighbors[:5]

		dRoutes, iRoadBuilders = _getMerchantRoutes_AI(iPlayer, pIgnoreUnit)

		dReach = {}
		if bWater:
				dReach = getShipReach_AI(iPlayer, pStartPlot, iUnitType)

		lOwnCities = []
		for loopCity in CvUtil.getCities(pPlayer):
				if bWater and ((loopCity.getX(), loopCity.getY()) not in dReach or not isShipPlot(loopCity.plot())):
						continue
				lOwnCities.append([loopCity, getCitySaleableGoods(loopCity, -1)])
		if not lOwnCities:
				return None

		lBest = None
		iBestScore = 0
		for [iDummy, iNeighbor] in lNeighbors:
				for pNeighborCity in CvUtil.getCities(gc.getPlayer(iNeighbor)):
						if bWater and ((pNeighborCity.getX(), pNeighborCity.getY()) not in dReach or not isShipPlot(pNeighborCity.plot())):
								continue
						pNeighborPlot = pNeighborCity.plot()
						lNeighborGoods = None
						for [pCity, lGoods] in lOwnCities:
								pCityPlot = pCity.plot()
								if not bWater and pCityPlot.getArea() != pNeighborPlot.getArea():
										continue
								iDistance = plotDistance(pCity.getX(), pCity.getY(), pNeighborCity.getX(), pNeighborCity.getY()) - 1
								if iDistance > iAITradeMaxDistance:
										continue
								if dRoutes.get(_getRouteKey(pCity.getX(), pCity.getY(), pNeighborCity.getX(), pNeighborCity.getY()), 0) >= iAITradeMaxPerRoute:
										continue

								# Gewinn je Richtung, Ware nur wenn sie etwas bringt
								if lNeighborGoods is None:
										lNeighborGoods = getCitySaleableGoods(pNeighborCity, -1)
								eBonus1, iProfit1 = _getBestBonus_AI(pCity, pNeighborCity, lGoods, iPlayer, iUnitType)
								eBonus2, iProfit2 = _getBestBonus_AI(pNeighborCity, pCity, lNeighborGoods, iPlayer, iUnitType)
								iProfit = iProfit1 + iProfit2
								if iProfit < max(iAITradeMinProfit, iDistance):
										continue

								# fertige Handelsstrasse (nur Landweg)
								bRoad = False
								if not bWater:
										bRoad = getPlotTradingRoad(pCityPlot, pNeighborPlot) is None
										if not bRoad and iRoadBuilders >= iAITradeMaxRoadBuilders:
												continue

								# Luftlinie ist der kuerzeste Weg, besser kann die Wertung nicht werden
								iFactor = 100
								if bRoad:
										iFactor = 150
								if iProfit * iFactor / max(1, iDistance) <= iBestScore:
										continue

								if not bWater:
										iDistance = CyMap().calculatePathDistance(pCityPlot, pNeighborPlot)
										if iDistance == -1 or iDistance > iAITradeMaxDistance:
												continue
										if iProfit < max(iAITradeMinProfit, iDistance):
												continue
										# Tiere und Barbaren am Weg: ohne Strasse gar keine, mit Strasse hoechstens eine
										iDanger = _getRouteDanger_AI(iPlayer, pCityPlot, pNeighborPlot)
										if iDanger > 1 or iDanger > 0 and not bRoad:
												continue

								iScore = iProfit * iFactor / max(1, iDistance)
								if iScore > iBestScore:
										iBestScore = iScore
										lBest = [pCity, pNeighborCity, eBonus1, eBonus2]
		return lBest


# Ware mit dem hoechsten Wert von pCityFrom nach pCityTo, sonst [-1, 0]
# Wert = Gewinn inkl. echtem Einkaufspreis
# Strategische Ressource, die der KI fehlt und in die eigene Stadt geht: Zuschlag, auch bei kleinem Gewinn
def _getBestBonus_AI(pCityFrom, pCityTo, lGoods, iPlayer, iUnitType):
		pPlayer = gc.getPlayer(iPlayer)
		bOwnImport = pCityTo.getOwner() == iPlayer
		eBest = -1
		iBest = 0
		for eBonus in lGoods:
				iProfit = _calcBonusProfit(pCityFrom, pCityTo, eBonus, iPlayer, iUnitType)
				if bOwnImport and eBonus in L.LBonusStrategic and not pPlayer.hasBonus(eBonus):
						iProfit += iAITradeStrategicBonus
				if iProfit > iBest:
						iBest = iProfit
						eBest = eBonus
		return [eBest, iBest]


# Gleicher Schluessel fuer A-B und B-A
def _getRouteKey(iX1, iY1, iX2, iY2):
		if (iX1, iY1) < (iX2, iY2):
				return (iX1, iY1, iX2, iY2)
		return (iX2, iY2, iX1, iY1)


# Zaehlt Haendler je Route und Haendler auf Routen ohne fertige Handelsstrasse
def _getMerchantRoutes_AI(iPlayer, pIgnoreUnit):
		dRoutes = {}
		iRoadBuilders = 0
		pPlayer = gc.getPlayer(iPlayer)
		(loopUnit, pIter) = pPlayer.firstUnit(False)
		while loopUnit:
				if loopUnit.getUnitType() in L.LTradeUnits and int(CvUtil.getScriptData(loopUnit, ["autA", "t"], 0)):
						if pIgnoreUnit is None or loopUnit.getID() != pIgnoreUnit.getID():
								iX1 = CvUtil.getScriptData(loopUnit, ["autX1"], -1)
								iY1 = CvUtil.getScriptData(loopUnit, ["autY1"], -1)
								iX2 = CvUtil.getScriptData(loopUnit, ["autX2"], -1)
								iY2 = CvUtil.getScriptData(loopUnit, ["autY2"], -1)
								if iX1 != -1 and iX2 != -1:
										tKey = _getRouteKey(iX1, iY1, iX2, iY2)
										dRoutes[tKey] = dRoutes.get(tKey, 0) + 1
										if loopUnit.getDomainType() == DomainTypes.DOMAIN_LAND:
												if getPlotTradingRoad(CyMap().plot(iX1, iY1), CyMap().plot(iX2, iY2)) is not None:
														iRoadBuilders += 1
				(loopUnit, pIter) = pPlayer.nextUnit(pIter, False)
		return dRoutes, iRoadBuilders


# Felder entlang der Luftlinie (mit Nachbarfeldern) mit sichtbaren feindlichen Einheiten, Tiere und Barbaren eingeschlossen
def _getRouteDanger_AI(iPlayer, pPlot1, pPlot2):
		iX1 = pPlot1.getX()
		iY1 = pPlot1.getY()
		iDX = pPlot2.getX() - iX1
		iDY = pPlot2.getY() - iY1
		pMap = CyMap()
		if pMap.isWrapX():
				iW = pMap.getGridWidth()
				if iDX > iW / 2:
						iDX -= iW
				elif iDX < -iW / 2:
						iDX += iW
		if pMap.isWrapY():
				iH = pMap.getGridHeight()
				if iDY > iH / 2:
						iDY -= iH
				elif iDY < -iH / 2:
						iDY += iH
		iSteps = max(abs(iDX), abs(iDY))
		dChecked = {}
		iDanger = 0
		for k in range(1, iSteps):
				iStepX = int(round(float(iDX * k) / iSteps))
				iStepY = int(round(float(iDY * k) / iSteps))
				for ex in range(-1, 2):
						for ey in range(-1, 2):
								pLoopPlot = plotXY(iX1, iY1, iStepX + ex, iStepY + ey)
								if pLoopPlot is None or pLoopPlot.isNone() or pLoopPlot.isCity():
										continue
								tKey = (pLoopPlot.getX(), pLoopPlot.getY())
								if tKey in dChecked:
										continue
								dChecked[tKey] = 1
								if pLoopPlot.isVisibleEnemyUnit(iPlayer):
										iDanger += 1
		return iDanger


# KI: Haendler ohne Route vorhanden oder schon in Produktion
def hasIdleMerchant_AI(pPlayer):
		(loopUnit, pIter) = pPlayer.firstUnit(False)
		while loopUnit:
				if loopUnit.getUnitType() in L.LTradeUnits and not int(CvUtil.getScriptData(loopUnit, ["autA", "t"], 0)):
						return True
				(loopUnit, pIter) = pPlayer.nextUnit(pIter, False)
		for loopCity in CvUtil.getCities(pPlayer):
				if loopCity.getProductionUnit() in L.LTradeUnits:
						return True
		return False


# Returns list of iPlayer's cities and the luxuries in their reach (saleable). Cities without luxuries are skipped.
# e.g. returns [ [pCity1, [3, 34, 7]], [pCity2, [3, 7, 13] ]


def _getPlayerLuxuryCities(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		lCityList = []
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone() and loopCity.getOwner() == pPlayer.getID():  # only valid cities
						lLuxuryGoods = _getCityLuxuries(loopCity)
						if lLuxuryGoods:
								lCityList.append([loopCity, lLuxuryGoods])
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		return lCityList

# Returns list of the luxuries in reach of pCity (saleable). Used by AI trade route determination.


def _getCityLuxuries(pCity):
		lBonuses = getCitySaleableGoods(pCity, -1)
		lBonuses2 = CvUtil.getIntersection(L.LBonusStrategic, lBonuses)
		lBonuses2 += CvUtil.getIntersection(L.LBonusRarity, lBonuses)
		lBonuses2 += CvUtil.getIntersection(L.LBonusLuxury, lBonuses)
		if lBonuses2:
				return lBonuses2
		lBonuses2 = CvUtil.getIntersection(L.LBonusPlantation, lBonuses)
		if lBonuses2:
				return lBonuses2
		return lBonuses

# Returns the iPlayer's biggest city depending on distance of pUnit


def _getBestCity4Trade(pUnit, iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		pUnitPlot = pUnit.plot()
		bWater = pUnit.getDomainType() == DomainTypes.DOMAIN_SEA

		iDistance = 99
		iPop = 0
		pCity = None
		(loopCity, pIter) = pPlayer.firstCity(False)
		while loopCity:
				if not loopCity.isNone():
						lBonuses = getCitySaleableGoods(loopCity, -1)
						if lBonuses:

								# PAE: Schiffe nur zu Kuestenstaedten
								if bWater and not loopCity.isCoastal(4):
										(loopCity, pIter) = pPlayer.nextCity(pIter, False)
										continue

								if bWater and loopCity.isCoastal(4):
										iLoopCityDistance = plotDistance(pUnitPlot.getX(), pUnitPlot.getY(), loopCity.getX(), loopCity.getY()) - 1
								else:
										iLoopCityDistance = CyMap().calculatePathDistance(pUnitPlot, loopCity.plot())

								iLoopCityPop = loopCity.getPopulation()
								if iLoopCityDistance > -1 and (iLoopCityPop > iPop or iLoopCityPop == iPop) and iLoopCityDistance < iDistance:
										iDistance = iLoopCityDistance
										iPop = iLoopCityPop
										pCity = loopCity
				(loopCity, pIter) = pPlayer.nextCity(pIter, False)
		return pCity

############# Cities with special bonus order #################
# tsb: TradeSpecialBonus
# tst: TradeSpecialTurns


def doUpdateCitiesWithSpecialBonus(iGameTurn):
		global iCitiesSpecialBonus

		# Sofort Auftrag starten, wenn es aktuell keine gibt
		if iCitiesSpecialBonus < 1:
				addCityWithSpecialBonus(iGameTurn)

		# Cities mit Special Trade Bonus herausfinden
		for i in range(gc.getMAX_PLAYERS()):
				loopPlayer = gc.getPlayer(i)
				if loopPlayer.isAlive() and not loopPlayer.isBarbarian():
						(loopCity, pIter) = loopPlayer.firstCity(False)
						while loopCity:
								if not loopCity.isNone() and loopCity.getOwner() == loopPlayer.getID():  # only valid cities
										iTurn = CvUtil.getScriptData(loopCity, ["tst"], -1)
										if iTurn != -1 and iTurn <= iGameTurn:
												removeSpecialOrderVisibility(loopCity)
												eBonus = CvUtil.getScriptData(loopCity, ["tsb"], -1)
												CvUtil.removeScriptData(loopCity, "tsb")
												CvUtil.removeScriptData(loopCity, "tst")
												iCitiesSpecialBonus -= 1
												if eBonus != -1:
														iCityOwner = loopCity.getOwner()
														pPlayer = gc.getPlayer(iCityOwner)
														pTeam = gc.getTeam(pPlayer.getTeam())
														iActivePlayer = gc.getGame().getActivePlayer()
														if iActivePlayer != -1 and pTeam.isHasMet(gc.getPlayer(iActivePlayer).getTeam()):
																# Die Stadt % verlangt nicht mehr nach % und hat den Auftrag zurueckgezogen
																sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_1", (loopCity.getName(), gc.getBonusInfo(eBonus).getDescription()))
																CyInterface().addMessage(iActivePlayer, True, 10, sMessage, None, 2, None, ColorTypes(13), 0, 0, False, False)
																#CvUtil.pyPrint(sMessage)
										elif iTurn != -1:
												# 7.22 neu aufgedeckte Teams und Spielstaende aus 7.21
												doSpecialOrderVisibility(loopCity)
								(loopCity, pIter) = loopPlayer.nextCity(pIter, False)


# 7.22 Stadt mit Sonderauftrag bleibt fuer menschliche Teams sichtbar, die sie schon aufgedeckt haben
# tsv: Liste der Teams mit zusaetzlicher Sicht auf das Stadtfeld
def doSpecialOrderVisibility(pCity):
		pPlot = pCity.plot()
		iCityTeam = pCity.getTeam()
		lTeams = CvUtil.getScriptData(pCity, ["tsv"], [])
		bChanged = False
		for iTeam in range(gc.getMAX_CIV_TEAMS()):
				if iTeam == iCityTeam or iTeam in lTeams:
						continue
				pTeam = gc.getTeam(iTeam)
				if pTeam.isAlive() and pTeam.isHuman() and pPlot.isRevealed(iTeam, False):
						pPlot.changeVisibilityCount(iTeam, 1, -1)
						lTeams.append(iTeam)
						bChanged = True
		if bChanged:
				CvUtil.addScriptData(pCity, "tsv", lTeams)


def removeSpecialOrderVisibility(pCity):
		lTeams = CvUtil.getScriptData(pCity, ["tsv"], [])
		if not lTeams:
				return
		pPlot = pCity.plot()
		for iTeam in lTeams:
				pPlot.changeVisibilityCount(iTeam, -1, -1)
		CvUtil.removeScriptData(pCity, "tsv")


# PAE 7.24: Laender, in deren Staedten es die Ware zu kaufen gibt, als dict Ware = Liste der Spieler
def getSpecialOrderSuppliers(lBonuses):
		dSuppliers = {}
		for i in range(gc.getMAX_PLAYERS()):
				loopPlayer = gc.getPlayer(i)
				if loopPlayer.isAlive() and not loopPlayer.isBarbarian():
						lCities = CvUtil.getCities(loopPlayer)
						for iBonus in lBonuses:
								for loopCity in lCities:
										if loopCity.hasBonus(iBonus):
												dSuppliers.setdefault(iBonus, []).append(i)
												break
		return dSuppliers


def addCityWithSpecialBonus(iGameTurn):
		global iCitiesSpecialBonus
		global iMaxCitiesSpecialBonus
		lTurns = [20, 25, 30, 35, 40]
		# Max 3 cities
		if iCitiesSpecialBonus >= iMaxCitiesSpecialBonus:
				return

		LSpecialBonuses = L.LBonusLuxury + L.LBonusRarity

		# PAE 7.24: Waren laufender Auftraege je Land, keine Ware doppelt im selben Land
		dOrders = {}
		lNewCities = []
		for i in range(gc.getMAX_PLAYERS()):
				loopPlayer = gc.getPlayer(i)
				if loopPlayer.isAlive():
						# get cities
						if not loopPlayer.isHuman() and not loopPlayer.isBarbarian():
								(loopCity, pIter) = loopPlayer.firstCity(False)
								while loopCity:
										if not loopCity.isNone() and loopCity.getOwner() == loopPlayer.getID():  # only valid cities
												iTurn = CvUtil.getScriptData(loopCity, ["tst"], -1)
												if iTurn == -1:
														lNewCities.append(loopCity)
												else:
														dOrders.setdefault(i, []).append(CvUtil.getScriptData(loopCity, ["tsb"], -1))
										(loopCity, pIter) = loopPlayer.nextCity(pIter, False)

		# PAE 7.24: nur Waren, die ein anderes Land liefern kann, sonst ist der Auftrag unerfuellbar
		dSuppliers = getSpecialOrderSuppliers(LSpecialBonuses)

		iTry = 0
		while lNewCities and iTry < 3:

				# Stadt auswaehlen
				pCity = lNewCities[CvUtil.myRandom(len(lNewCities), "city addCityWithSpecialBonus")]
				# Besitzer herausfinden
				pTeamCity = gc.getTeam(gc.getPlayer(pCity.getOwner()).getTeam())

				# Bonusgut herausfinden
				lNewBonus = []
				for iBonus in LSpecialBonuses:
						if not pCity.hasBonus(iBonus) and iBonus not in dOrders.get(pCity.getOwner(), []):
								# Ware aus dem eigenen Land zaehlt beim Verkauf nicht
								if not [i for i in dSuppliers.get(iBonus, []) if i != pCity.getOwner()]:
										continue
								iBonusTech = gc.getBonusInfo(iBonus).getTechReveal()
								if pTeamCity.isHasTech(iBonusTech):
										lNewBonus.append(iBonus)

				# Bonus setzen wenn die Stadt nicht eh schon alles hat.
				if len(lNewBonus) > 0:
						# Globale Variable setzen
						iCitiesSpecialBonus += 1
						
						# Dauer auswaehlen
						iTurns = lTurns[CvUtil.myRandom(len(lTurns), "turns addCityWithSpecialBonus")]
						
						CvUtil.addScriptData(pCity, "tst", iGameTurn+iTurns)
						eBonus = lNewBonus[CvUtil.myRandom(len(lNewBonus), "bonus addCityWithSpecialBonus")]
						CvUtil.addScriptData(pCity, "tsb", eBonus)
						doSpecialOrderVisibility(pCity)
						iCityOwner = pCity.getOwner()
						pPlayer = gc.getPlayer(iCityOwner)
						pTeam = gc.getTeam(pPlayer.getTeam())
						iActivePlayer = gc.getGame().getActivePlayer()
						if iActivePlayer != -1 and pTeam.isHasMet(gc.getPlayer(iActivePlayer).getTeam()):
								# Die Stadt %s1 bietet einen Sonderauftrag an und verlangt nach %s2.
								sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_2", (pCity.getName(), gc.getBonusInfo(eBonus).getDescription()))
								CyInterface().addMessage(iActivePlayer, True, 10, sMessage, None, 2, None, ColorTypes(11), 0, 0, False, False)
								#CvUtil.pyPrint(sMessage)
						break
				else:
						iTry += 1
						lNewCities.remove(pCity)

# ---------------

# PAE 7.24: Truppen, die die Stadt als Dank fuer einen Sonderauftrag schenken kann, staerkste zuerst
# eigene Einheiten des Volkes zaehlen wie 2 Staerke mehr, volle Einheitenlimits des Haendlers werden beachtet
def getSpecialOrderTroops(pCity, pPlayer):
		eCiv = gc.getCivilizationInfo(gc.getPlayer(pCity.getOwner()).getCivilizationType())
		lUnits = []
		lOwnUnits = []
		for sClass in ["SPECIAL1", "SPECIAL2", "SPECIAL3", "SPECIAL4", "ELITE1", "ELITE2", "ELITE3"]:
				iUnit = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_" + sClass))
				if iUnit != -1:
						lUnits.append(iUnit)
						lOwnUnits.append(iUnit)
		for sUnit in ["AXEMAN2", "REFLEX_ARCHER", "KAMPFHUND", "SKIRMISHER", "AUXILIAR"]:
				iUnit = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_" + sUnit))
				if iUnit == -1:
						iUnit = gc.getInfoTypeForString("UNIT_" + sUnit)
				lUnits.append(iUnit)
		lNames = ["UNIT_WAR_ELEPHANT", "UNIT_ARABIA_CAMELARCHER", "UNIT_CAMEL_CATAPHRACT", "UNIT_SCHILDTRAEGER",
				"UNIT_SWORDSMAN_LATENE", "UNIT_WARBAND", "UNIT_COMPOSITE_ARCHER"]
		if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STABLE")):
				lNames += ["UNIT_HEAVY_HORSEMAN", "UNIT_CHARIOT", "UNIT_HORSE_ARCHER"]
		for sUnit in lNames:
				lUnits.append(gc.getInfoTypeForString(sUnit))

		lSort = []
		lDone = []
		for iUnit in lUnits:
				if iUnit == -1 or iUnit in lDone:
						continue
				lDone.append(iUnit)
				pUnitInfo = gc.getUnitInfo(iUnit)
				if pCity.canTrain(iUnit, 0, 0) and not pPlayer.isUnitClassMaxedOut(pUnitInfo.getUnitClassType(), 0):
						iValue = pUnitInfo.getCombat()
						if iUnit in lOwnUnits:
								iValue += 2
						lSort.append((-iValue, len(lSort), iUnit))
		lSort.sort()
		return [tItem[2] for tItem in lSort]


# In doSellBonus
# PAE 7.24: Rueckgabe True, wenn der Auftrag erfuellt wurde, den doppelten Verkaufspreis zahlt doSellBonus


def _doCheckCitySpecialBonus(pUnit, pCity, eBonus):
		global iCitiesSpecialBonus
		eCityBonus = CvUtil.getScriptData(pCity, ["tsb"], -1)
		if eCityBonus == -1 or eCityBonus != eBonus:
				return False

		iCitiesSpecialBonus -= 1
		removeSpecialOrderVisibility(pCity)
		CvUtil.removeScriptData(pCity, "tsb")
		CvUtil.removeScriptData(pCity, "tst")
		iPlayer = pUnit.getOwner()
		pPlayer = gc.getPlayer(iPlayer)
		iCityOwner = pCity.getOwner()
		pCityOwner = gc.getPlayer(iCityOwner)
		iActivePlayer = gc.getGame().getActivePlayer()
		if iPlayer == iActivePlayer:
				# Ihr konntet einen Spezialauftrag abschließen!
				sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_4", ("",))
				CyInterface().addMessage(iActivePlayer, True, 10, sMessage, "AS2D_WELOVEKING", 2, None, ColorTypes(13), 0, 0, False, False)
		elif iActivePlayer != -1:
				# %s1 konnte einen Sonderauftrag einer Stadt abschließen.
				sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_3", (pPlayer.getName(),))
				CyInterface().addMessage(iActivePlayer, True, 10, sMessage, None, 2, None, ColorTypes(13), 0, 0, False, False)

		# Belohnungen
		iGoldkarren = gc.getInfoTypeForString("UNIT_GOLDKARREN")
		szGifts = ""

		# Beziehung +2, hoechstens bis Sonderhaltung +6
		iAttitude = 0
		if not pCityOwner.isHuman():
				iAttitude = max(0, min(iSpecialOrderAttitude, iSpecialOrderAttitudeMax - pCityOwner.AI_getAttitudeExtra(iPlayer)))
				if iAttitude > 0:
						pCityOwner.AI_changeAttitudeExtra(iPlayer, iAttitude)
						if pPlayer.isHuman():
								sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_7", (pCityOwner.getName(), pCityOwner.getCivilizationShortDescriptionKey(), iAttitude))
								CyInterface().addMessage(iPlayer, True, 10, sMessage, None, 2, None, ColorTypes(13), 0, 0, False, False)

		# immer 2 Spezialeinheiten, ohne passende Truppe Goldkarren
		lTroops = getSpecialOrderTroops(pCity, pPlayer)
		lNewUnits = lTroops[:iSpecialOrderTroops]
		while len(lNewUnits) < iSpecialOrderTroops:
				if lTroops:
						lNewUnits.append(lTroops[0])
				else:
						lNewUnits.append(iGoldkarren)

		# Tech: die teuerste, die der Haendler gerade selbst erforschen koennte
		pTeamMerchant = gc.getTeam(pPlayer.getTeam())
		pTeamCity = gc.getTeam(pCityOwner.getTeam())
		iTech = -1
		iTechCost = -1
		for i in range(gc.getNumTechInfos()):
				if pTeamCity.isHasTech(i) and not pTeamMerchant.isHasTech(i):
						if gc.getTechInfo(i) is not None and gc.getTechInfo(i).isTrade() and pPlayer.canResearch(i, False):
								iCost = pTeamMerchant.getResearchCost(i)
								if iCost > iTechCost:
										iTech = i
										iTechCost = iCost

		if iTech != -1:
				if pPlayer.getCurrentResearch() == iTech:
						pTeamMerchant.setResearchProgress(iTech, gc.getTechInfo(iTech).getResearchCost()-1, iPlayer)
				pTeamMerchant.setHasTech(iTech, 1, iPlayer, 0, 1)
				szGifts = gc.getTechInfo(iTech).getType()
				if pPlayer.isHuman():
						# Gratulation! Voller Dankbarkeit wurdet Ihr mit dem Wissen "[COLOR_HIGHLIGHT_TEXT]%s1[COLOR_REVERT]" belohnt!
						sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_POPUP_GETTING_TECH_2", (gc.getTechInfo(iTech).getDescription(), ))
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
						popupInfo.setText(sMessage)
						popupInfo.addPopup(iPlayer)
				else:
						pPlayer.clearResearchQueue()

		# ohne Tech zusaetzlich zufaellige Geschenke
		else:
				lGift = lTroops + [iGoldkarren] * 4
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_STABLE")):
						lGift.append(gc.getInfoTypeForString("UNIT_HORSE"))
				# Slave
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENQUARTIERE")) and not pCity.isHasReligion(gc.getInfoTypeForString("RELIGION_CHRISTIANITY")):
						lGift.append(gc.getInfoTypeForString("UNIT_SLAVE"))
				# Elefant
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE")):
						lGift.append(gc.getInfoTypeForString("UNIT_ELEFANT"))
				# Kamel
				if pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_CAMEL_STABLE")):
						lGift.append(gc.getInfoTypeForString("UNIT_CAMEL"))

				#  0 = WORLDSIZE_DUEL
				#  1 = WORLDSIZE_TINY
				#  2 = WORLDSIZE_SMALL
				#  3 = WORLDSIZE_STANDARD
				#  4 = WORLDSIZE_LARGE
				#  5 = WORLDSIZE_HUGE
				iRange = gc.getMap().getWorldSize() + 3
				for _ in range(iRange):
						lNewUnits.append(lGift[CvUtil.myRandom(len(lGift), "Choose gift units")])

		# Einheiten erstellen
		bTroops = False
		bTreasure = False
		for iNewUnit in lNewUnits:
				# das Limit kann durch die Geschenke selbst voll werden
				if iNewUnit in lTroops and pPlayer.isUnitClassMaxedOut(gc.getUnitInfo(iNewUnit).getUnitClassType(), 0):
						iNewUnit = iGoldkarren
				if iNewUnit in lTroops:
						iNewUnitAIType = UnitAITypes.UNITAI_ATTACK
						bTroops = True
				else:
						iNewUnitAIType = UnitAITypes.NO_UNITAI
						bTreasure = True
				pPlayer.initUnit(iNewUnit, pCity.getX(), pCity.getY(), iNewUnitAIType, DirectionTypes.DIRECTION_SOUTH)
				szGifts += " " + gc.getUnitInfo(iNewUnit).getType()

		# Meldungen nur einmal
		if pPlayer.isHuman():
				if bTroops:
						# Hoch erfreut schließen sich einige abenteuerlustige Einwohner Eurem großzügigen Reich an.
						sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_5", ("",))
						CyInterface().addMessage(iPlayer, True, 10, sMessage, "AS2D_WELOVEKING", 2, None, ColorTypes(13), 0, 0, False, False)
				if bTreasure:
						# Voller Dankbarkeit übergibt Euch die Stadt % einige ihrer Kostbarkeiten.
						sMessage = CyTranslator().getText("TXT_KEY_MESSAGE_TRADE_SPECIAL_6", (pCity.getName(),))
						CyInterface().addMessage(iPlayer, True, 10, sMessage, "AS2D_WELOVEKING", 2, None, ColorTypes(13), 0, 0, False, False)

		gc.getGame().logAIDecision(1, "P%d SONDERAUFTRAG erfuellt fuer P%d mit %s: Haltung +%d, %s" % (iPlayer, iCityOwner, gc.getBonusInfo(eBonus).getType(), iAttitude, szGifts.strip()))
		return True


# Merchant units robbery / Handelskarren ausrauben

def doMerchantRobbery(pUnit, pPlot, pOldPlot):

		# Merchant can be robbed
		eBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
		if eBonus != -1 and pPlot.getNumUnits() == 1 and pOldPlot.getNumUnits() == 0 and not pPlot.isCity():

				barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
				iBarbCities = barbPlayer.getNumCities()
				#  0 = WORLDSIZE_DUEL
				#  1 = WORLDSIZE_TINY
				#  2 = WORLDSIZE_SMALL
				#  3 = WORLDSIZE_STANDARD
				#  4 = WORLDSIZE_LARGE
				#  5 = WORLDSIZE_HUGE
				iMapSize = gc.getMap().getWorldSize() + 1

				# Chance in %
				iMinimumChance = 1
				# PAE V+VI
				#if iBarbCities > 6 * iMapSize:
				#		iChance = 4
				#elif iBarbCities > 3 * iMapSize:
				#		iChance = 2
				#else:
				#		iChance = iMinimumChance
				# PAE VII
				iChance = max(1,int(iBarbCities/iMapSize))

				iCalcChance = int(100/iChance)

				iRand = CvUtil.myRandom(iCalcChance, "Handelskarren-Ueberfall")
				if iRand == 1:
						bKill = False
						iPlayer = pUnit.getOwner()
						iPromo = gc.getInfoTypeForString("PROMOTION_SCHUTZ")  # Begleitschutz / Escort

						# ohne Begleitschutz
						if not pUnit.isHasPromotion(iPromo):

								if gc.getPlayer(iPlayer).isHuman():
										iRand = CvUtil.myRandom(5, "Handelskarren ausgeraubt Text")
										if iRand == 1:
												text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_1", (0, 0))
												bKill = True
										elif iRand == 2:
												text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_2", (0, 0))
												bKill = True
										elif iRand == 3:
												text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_3", (0, 0))
										elif iRand == 4:
												text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_4", (0, 0))
												bKill = True
										else:
												text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_0", (0, 0))
										CyInterface().addMessage(iPlayer, True, 5, text, "AS2D_UNITCAPTURE", 2, "Art/Interface/Buttons/Units/button_merchant.dds", ColorTypes(7), pPlot.getX(), pPlot.getY(), True, True)

										# PopUp Message
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										popupInfo.setText(text)
										popupInfo.addPopup(iPlayer)

								elif pPlot.getOwner() != -1:
										if gc.getPlayer(pPlot.getOwner()).isHuman():
												CyInterface().addMessage(pPlot.getOwner(), True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_1_1", (gc.getPlayer(pUnit.getOwner()).getCivilizationAdjective(3), 0)),
																								 None, 2, "Art/Interface/Buttons/Units/button_merchant.dds", ColorTypes(14), pPlot.getX(), pPlot.getY(), True, True)

								# PAE Trade: Einheit leeren
								CvUtil.removeScriptData(pUnit, "b")
								# DERTUEK
								CvUtil.removeScriptData(pUnit, "x")
								CvUtil.removeScriptData(pUnit, "y")
								CvUtil.removeScriptData(pUnit, "originCiv")
								# PAE 7.23 Kreise neu zeichnen
								CyInterface().setDirty(InterfaceDirtyBits.ColoredPlots_DIRTY_BIT, True)

						# mit Begleitschutz
						else:
								iRand = CvUtil.myRandom(6, "Handelskarren ausgeraubt mit Begleitschutz")
								# PAE VII: 50% (Achtung, Texte entsprechen dem iRand-String. iRand nicht ohne TXT_KEYs ändern)
								if iRand < 3:
										pUnit.setHasPromotion(iPromo, False)
								if gc.getPlayer(iPlayer).isHuman():
										text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_" + str(5 + iRand), (0, 0))
										CyInterface().addMessage(iPlayer, True, 5, text, "AS2D_COMBAT_UNIT", 2, "Art/Interface/Buttons/Units/button_merchant.dds", ColorTypes(14), pPlot.getX(), pPlot.getY(), True, True)

										# PopUp Message
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
										popupInfo.setText(text)
										popupInfo.addPopup(iPlayer)

						# Generelle Info zur Chance
						text = CyTranslator().getText("TXT_KEY_MESSAGE_MERCHANT_ROBBERY_INFO", (iChance, iMinimumChance))
						CyInterface().addMessage(iPlayer, True, 5, text, None, 2, None, ColorTypes(13), 0, 0, False, False)

						# Einheit killen
						if bKill:
								# pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
								pUnit.kill(True, -1)
								return


def getMaxTradeUnits():
		# Worldsize: 0 (Duell) - 5 (Huge)
		#if gc.getMap().getWorldSize() == 0: iMax = 2
		# elif gc.getMap().getWorldSize() == 1: iMax = 3
		# elif gc.getMap().getWorldSize() == 2: iMax = 4
		# elif gc.getMap().getWorldSize() == 3: iMax = 5
		# elif gc.getMap().getWorldSize() == 4: iMax = 6
		# else: iMax = 8
		iMax = 10
		return iMax


def getCountTradeUnits(pPlayer):
		iAnz = pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_CARAVAN"))
		iAnz += pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANT_MAN"))
		iAnz += pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANT"))
		iAnz += pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_TRADE_MERCHANTMAN"))
		iAnz += pPlayer.getUnitClassCountPlusMaking(gc.getInfoTypeForString("UNITCLASS_CARVEL_TRADE"))
		return iAnz


def getCountTradePosts(pPlayer):
		return pPlayer.getBuildingClassCount(gc.getInfoTypeForString("BUILDINGCLASS_TRADEPOST"))


def getCountTradeTraits(pPlayer):
		i = 0
		if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_FINANCIAL")): i += 1
		if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_MARITIME")): i += 1
		return i


def getCountTradeTechs(pPlayer):
		i = 0
		pTeam = gc.getTeam(pPlayer.getTeam())
		if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MAGNETISM")): i += 1
		if pTeam.isHasTech(gc.getInfoTypeForString("TECH_KARTOGRAPHIE")): i += 1
		return i


def getCountTradeCivic(pPlayer):
		i = 0
		if pPlayer.isCivic(gc.getInfoTypeForString("CIVIC_PRIVATWIRTSCHAFT")): i += 1
		return i


def getPossibleTradeUnits(pPlayer):
		iAnzMax = getMaxTradeUnits()
		#iAnz = pPlayer.getNumCities()
		iAnz = getCountTradePosts(pPlayer)

		# iAnz > 0 weil man zumindest 1 Handelsposten haben muss
		if iAnz > 0 and iAnz < iAnzMax:
				iAnz += getCountTradeTraits(pPlayer)
				if iAnz < iAnzMax: iAnz += getCountTradeCivic(pPlayer)
				if iAnz < iAnzMax: iAnz += getCountTradeTechs(pPlayer)

		return min(iAnz, iAnzMax)


def canCreateTradeUnit(pPlayer, pCity):
		iAnz = getCountTradeUnits(pPlayer)

		# check Order Queue in dieser Stadt
		for iOrderCurrentCity in range(pCity.getOrderQueueLength()):
				pOrder = pCity.getOrderFromQueue(iOrderCurrentCity)
				if pOrder.eOrderType == OrderTypes.ORDER_TRAIN and pOrder.iData1 in L.LTradeUnits and not pPlayer.isTurnActive():
						iAnz -= 1
						break

		if iAnz < getPossibleTradeUnits(pPlayer): return True
		return False
