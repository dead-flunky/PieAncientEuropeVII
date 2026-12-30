# Sid Meier's Civilization 4
# Copyright Firaxis Games 2005
from CvPythonExtensions import (CyGlobalContext, CyArtFileMgr, CyTranslator,
																FontTypes, NotifyCode, WidgetTypes, PanelStyles,
																CyInterface, InterfaceDirtyBits, CyGame, CyCamera,
																CommerceTypes, CyMessageControl,
																PopupStates, ButtonPopupTypes, CyPopupInfo,
																ButtonStyles, FontSymbols, ControlTypes, CivilopediaPageTypes,
																YieldTypes, TableStyles, ChatTargetTypes)
import CvUtil
if not CvUtil.isPitbossHost():
		from CvPythonExtensions import CyGInterfaceScreen
# import ScreenInput
import CvScreenEnums
import PAE_Cultivation
import PAE_Vassal
import PAE_City
#import PAE_Lists as L <= geht hier nicht ;(

# TODO remove
# DEBUG code for Python 3 linter
# unicode = str
# xrange = range

# IMPORTANT INFORMATION
#
# All widget names MUST be unique when creating screens.  If you create
# a widget named 'Hello', and then try to create another named 'Hello', it
# will modify the first hello.
#
# Also, when attaching widgets, 'Background' is a reserve word meant for
# the background widget.  Do NOT use 'Background' to name any widget, but
# when attaching to the background, please use the 'Background' keyword.
#  Thanks to Lee Reeves, AKA Taelis on civfanatics.com
#  Thanks to Solver

# globals
gc = CyGlobalContext()
ArtFileMgr = CyArtFileMgr()
localText = CyTranslator()

class CvDomesticAdvisor:
		"Domestic Advisor Screen"

		def __init__(self):
				self.listSelectedCities = []

				self.WIDGET_ID = "DomesticScreenWidget"
				self.nWidgetCount = 0
				self.iActiveTab = 1
				self.lTabWidgets = []

		# Screen construction function

		def interfaceScreen(self):

				player = gc.getPlayer(gc.getGame().getActivePlayer())

				# Create a new screen, called DomesticAdvisor, using the file CvDomesticAdvisor.py for input
				screen = self.getScreen()

				self.nScreenWidth = screen.getXResolution() - 30
				self.nScreenHeight = screen.getYResolution() - 210
				self.nTableWidth = self.nScreenWidth - 85  # 35
				# PAE 7.21: Seite 7 beginnt wie 2, 4 und 5 bei Y 61
				if self.iActiveTab in [2,4,5,7]:
						self.nTableHeight = self.nScreenHeight - 125
				# PAE 7.24 Seite 8 mit zwei Textzeilen unter der Tabelle
				elif self.iActiveTab == 8:
						self.nTableHeight = self.nScreenHeight - 170
				else:
						self.nTableHeight = self.nScreenHeight - 85
				self.nNormalizedTableWidth = 970

				self.nFirstSpecialistX = 30
				self.nSpecialistY = self.nScreenHeight - 55
				self.nSpecialistWidth = 32
				self.nSpecialistLength = 32
				self.nSpecialistDistance = 100

				# Offset from Specialist Image/Size for the Specialist Plus/Minus buttons
				self.nPlusOffsetX = -4
				self.nMinusOffsetX = 16
				self.nPlusOffsetY = self.nMinusOffsetY = 30
				self.nPlusHeight = 20
				self.nPlusWidth = self.nMinusWidth = self.nMinusHeight = 20

				# Offset from Specialist Image for the Specialist Text
				self.nSpecTextOffsetX = 40
				self.nSpecTextOffsetY = 10

				screen.setRenderInterfaceOnly(True)
				screen.setDimensions(15, 50, self.nScreenWidth, self.nScreenHeight)  # 15, 100
				screen.showScreen(PopupStates.POPUPSTATE_IMMEDIATE, False)

				# Here we set the background widget and exit button, and we show the screen
				#screen.addDDSGFC("DomesticAdvisorMainBG", ArtFileMgr.getInterfaceArtInfo("SCREEN_BG_OPAQUE").getPath(), 0, 0, self.nScreenWidth, self.nScreenHeight, WidgetTypes.WIDGET_GENERAL, -1, -1)
				screen.addPanel("DomesticAdvisorBG", u"", u"", True, False, 0, 0, self.nScreenWidth, self.nScreenHeight, PanelStyles.PANEL_STYLE_MAIN)
				screen.setText("DomesticExit", "Background", u"<font=4>" + localText.getText("TXT_KEY_PEDIA_SCREEN_EXIT", ()).upper() + u"</font>", CvUtil.FONT_RIGHT_JUSTIFY,
											 self.nScreenWidth - 25, self.nScreenHeight - 45, -0.1, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_CLOSE_SCREEN, -1, -1)
				# PB Mod Unpause MOD - Änderung auf PB Mod boolean
				if CvUtil.isPBMod():
						screen.setText("DomesticUnpause", "Background", localText.getText("TXT_KEY_MOD_UNPAUSE", ()).upper(), CvUtil.FONT_LEFT_JUSTIFY, 25, self.nScreenHeight - 45, -0.1, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_GENERAL, 301311, 2013 )

				# PAE: Page 2 for Slave Buildings
				# PAE: Page 3 for Cultivation
				# PAE: Page 4 for Specialists
				# PAE: Page 5 for Great Generals
				# PAE 7.21: Reiter als Schleife, 7. Reiter Gefahren, Abstand 62 statt 70 (passt auch bei 768 Pixel Hoehe)
				self.X_TABS = 40
				lTabKeys = ["TXT_KEY_DOMESTIC_ADVISOR_TAB1", "TXT_KEY_DOMESTIC_ADVISOR_TAB2", "TXT_KEY_TECH_KULTIVIERUNG",
						"TXT_KEY_LABEL_SPECIALISTS", "TXT_KEY_LABEL_GENERALS", "TXT_KEY_LABEL_BUILDING_PROMO", "TXT_KEY_DOMESTIC_ADVISOR_TAB_DANGER",
						"TXT_KEY_DOMESTIC_ADVISOR_TAB_CRAFT"]
				lTabButtons = ["Art/Interface/Buttons/Actions/button_emigrant.dds",
						gc.getSpecialistInfo(gc.getInfoTypeForString("SPECIALIST_SLAVE")).getButton(),
						"Art/Interface/Buttons/Actions/button_bonusverbreitung.dds",
						gc.getSpecialistInfo(gc.getInfoTypeForString("SPECIALIST_ENGINEER")).getButton(),
						gc.getSpecialistInfo(gc.getInfoTypeForString("SPECIALIST_GREAT_GENERAL")).getButton(),
						gc.getPromotionInfo(gc.getInfoTypeForString("PROMOTION_COMBAT5")).getButton(),
						"Art/Interface/Buttons/Actions/button_stadtbrand.dds",
						gc.getBuildingInfo(gc.getInfoTypeForString("BUILDING_SCHMIEDE_BRONZE")).getButton()]
				# PAE 7.24 8. Reiter Handwerk, bei wenig Hoehe weiter oben beginnen und enger setzen
				# Reihenfolge der Reiter von oben nach unten, die Zahlen sind die Seitennummern
				lTabOrder = [1, 7, 3, 8, 2, 4, 5, 6]
				iTabY = 90
				iTabStep = 62
				if self.nScreenHeight < iTabY + iTabStep * (len(lTabKeys) - 1) + 105:
						iTabY = 50
						iTabStep = min(62, (self.nScreenHeight - iTabY - 105) / (len(lTabKeys) - 1))

				self.deleteAllWidgets()

				self.lTabWidgets = []
				for iPos in range(len(lTabOrder)):
						iTab = lTabOrder[iPos] - 1
						szTabA = self.getNextWidgetName()
						szTabB = self.getNextWidgetName()
						self.lTabWidgets.append((szTabA, szTabB, iTab + 1))
						iY = iTabY + iTabStep * iPos
						screen.setImageButton(szTabA, lTabButtons[iTab], 18, iY, 46, 46, WidgetTypes.WIDGET_GENERAL, -1, -1)
						if self.iActiveTab == iTab + 1:
								szText = u"<font=1>" + localText.getColorText(lTabKeys[iTab], (), gc.getInfoTypeForString("COLOR_YELLOW")) + u"</font>"
						else:
								szText = u"<font=1>" + localText.getText(lTabKeys[iTab], ()) + u"</font>"
						screen.setText(szTabB, "", szText, CvUtil.FONT_CENTER_JUSTIFY, self.X_TABS, iY + 45, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				bCanLiberate = False
				(loopCity, iter) = player.firstCity(False)
				while(loopCity):
						# if not loopCity.isNone() and loopCity.getOwner() == player.getID(): #only valid cities
						if loopCity.getLiberationPlayer(False) != -1:
								bCanLiberate = True
								break
						(loopCity, iter) = player.nextCity(iter, False)

				if (bCanLiberate or player.canSplitEmpire()):
						screen.setImageButton("DomesticSplit", "", self.nScreenWidth - 180, self.nScreenHeight - 45, 28, 28,
																	WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_FREE_COLONY).getActionInfoIndex(), -1)
						screen.setStyle("DomesticSplit", "Button_HUDAdvisorVictory_Style")

				# Erase the flag?
				CyInterface().setDirty(InterfaceDirtyBits.MiscButtons_DIRTY_BIT, True)

				# Draw the city list
				self.drawContents()

		# Function to draw the contents of the cityList passed in
		def drawContents(self):

				# Get the screen and the player
				screen = self.getScreen()
				player = gc.getPlayer(CyGame().getActivePlayer())

				screen.moveToFront("Background")

				# Build the table
				if (self.iActiveTab == 8):
						lLimit, lLocal = PAE_City.getAdvisorBonusBuildings(player)
						screen.addTableControlGFC("CityListBackground", len(lLimit) + len(lLocal) + 2, 78, 61, self.nTableWidth, self.nTableHeight, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 7):
						screen.addTableControlGFC("CityListBackground", 16, 78, 61, self.nTableWidth, self.nTableHeight, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 6):
						screen.addTableControlGFC("CityListBackground", len(self.getPromoBuildings()) + 3, 78, 61, self.nTableWidth, self.nTableHeight - 50, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 5):
						screen.addTableControlGFC("CityListBackground", 12, 78, 61, self.nTableWidth, self.nTableHeight, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 4):
						screen.addTableControlGFC("CityListBackground", gc.getNumSpecialistInfos()+3, 78, 61, self.nTableWidth, self.nTableHeight, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 3):
						screen.addTableControlGFC("CityListBackground", len(self.getBonuses())+2, 78, 61, self.nTableWidth, self.nTableHeight - 65, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				elif (self.iActiveTab == 2):
						screen.addTableControlGFC("CityListBackground", 19, 78, 61, self.nTableWidth, self.nTableHeight - 25, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				else:
						screen.addTableControlGFC("CityListBackground", 22, 78, 21, self.nTableWidth, self.nTableHeight, True, False, 24, 24, TableStyles.TABLE_STYLE_STANDARD)
				screen.enableSelect("CityListBackground", True)
				screen.enableSort("CityListBackground")
				screen.setStyle("CityListBackground", "Table_StandardCiv_Style")

				# Loop through the cities
				i = 0
				(loopCity, iter) = player.firstCity(False)
				while loopCity:
						# if not loopCity.isNone() and loopCity.getOwner() == player.getID(): #only valid cities
						screen.appendTableRow("CityListBackground")
						if (loopCity.getName() in self.listSelectedCities):
								screen.selectRow("CityListBackground", i, True)
						if (self.iActiveTab == 8):
								self.updateTable8(loopCity, i)
						elif (self.iActiveTab == 7):
								self.updateTable7(loopCity, i)
						elif (self.iActiveTab == 6):
								self.updateTable6(loopCity, i)
						elif (self.iActiveTab == 5):
								self.updateTable5(loopCity, i)
						elif (self.iActiveTab == 4):
								self.updateTable4(loopCity, i)
						elif (self.iActiveTab == 3):
								self.updateTable3(loopCity, i)
						elif (self.iActiveTab == 2):
								self.updateTable2(loopCity, i)
						else:
								self.updateTable(loopCity, i)
						i += 1
						(loopCity, iter) = player.nextCity(iter, False)

				if (self.iActiveTab == 8):
						self.drawHeaders8()
				elif (self.iActiveTab == 7):
						self.drawHeaders7()
				elif (self.iActiveTab == 6):
						self.drawHeaders6()
				elif (self.iActiveTab == 5):
						self.drawHeaders5()
				elif (self.iActiveTab == 4):
						self.drawHeaders4()
				elif (self.iActiveTab == 3):
						self.drawHeaders3()
				elif (self.iActiveTab == 2):
						self.drawHeaders2()
				else:
						self.drawHeaders()

				self.drawSpecialists()

				screen.moveToBack("DomesticAdvisorBG")

				self.updateAppropriateCitySelection()

				CyInterface().setDirty(InterfaceDirtyBits.Domestic_Advisor_DIRTY_BIT, True)

		# PAE 7.24 Spaltenkopf Name mit Anzahl der Staedte, auf allen Seiten gleich
		def getNameHeader(self):
				iNumCities = gc.getPlayer(CyGame().getActivePlayer()).getNumCities()
				return localText.getText("TXT_KEY_DOMESTIC_ADVISOR_NAME", ()) + u" (" + localText.getText("TXT_KEY_CONCEPT_CITIES", ()) + u": %d)" % iNumCities

		# ################### PAGE 1 ###################################

		def drawHeaders(self):

				# Get the screen and the player
				screen = self.getScreen()

				iPlayer = CyGame().getActivePlayer()
				pTeam = gc.getTeam(gc.getPlayer(iPlayer).getTeam())

				# PAE Untere Buttons
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SOELDNERTUM")):
								screen.setImageButton(self.getNextWidgetName(), "Art/Interface/Buttons/Actions/button_action_mercenary_assign.dds", 80, self.nScreenHeight - 60, 46, 46, WidgetTypes.WIDGET_GENERAL, 709, -1)

				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_VASALLENTUM")):
						if len(PAE_Vassal.getVassals(iPlayer)):
								screen.setImageButton(self.getNextWidgetName(), "Art/Interface/Buttons/Civics/civic_buerger.dds", 140, self.nScreenHeight - 60, 46, 46, WidgetTypes.WIDGET_GENERAL, 764, 764)

				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Name Column
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Population Column
				# BTS: localText.getText("TXT_KEY_POPULATION", ())
				screen.setTableColumnHeader("CityListBackground", 2, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR)) + "</font>", (30 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Religion amount
				screen.setTableColumnHeader("CityListBackground", 3, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.RELIGION_CHAR)) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Cultivation status
				screen.setTableColumnHeader("CityListBackground", 4, "<font=2>" + (u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_COW")).getChar()) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Settled Slaves Column
				screen.setTableColumnHeader("CityListBackground", 5, "<font=2>" + (u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_SLAVES")).getChar()) + "</font>", (45 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Settled Glads Column
				screen.setTableColumnHeader("CityListBackground", 6, "<font=2>" + (u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_BRONZE")).getChar()) + "</font>", (30 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Happiness Column
				screen.setTableColumnHeader("CityListBackground", 7, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.HAPPY_CHAR)) + "</font>", (30 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Health Column
				screen.setTableColumnHeader("CityListBackground", 8, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.HEALTHY_CHAR)) + "</font>", (30 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Food Column
				screen.setTableColumnHeader("CityListBackground", 9, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_FOOD).getChar()) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Production Column
				screen.setTableColumnHeader("CityListBackground", 10, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_PRODUCTION).getChar()) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Gold Column
				screen.setTableColumnHeader("CityListBackground", 11, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar()) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Maintenance Column
				screen.setTableColumnHeader("CityListBackground", 12, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.BAD_GOLD_CHAR)) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Research Column
				screen.setTableColumnHeader("CityListBackground", 13, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_RESEARCH).getChar()) + "</font>", (40 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Espionage Column
				screen.setTableColumnHeader("CityListBackground", 14, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_ESPIONAGE).getChar()) + "</font>", (40 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Culture Column
				screen.setTableColumnHeader("CityListBackground", 15, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", (60 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Trade Column
				screen.setTableColumnHeader("CityListBackground", 16, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.TRADE_CHAR)) + "</font>", (35 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Great Person Column
				screen.setTableColumnHeader("CityListBackground", 17, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.GREAT_PEOPLE_CHAR)) + "</font>", (40 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Garrison Column, PAE 7.24 breiter fuer die Loyalitaet
				screen.setTableColumnHeader("CityListBackground", 18, "<font=2>" + (u"%c (LOY)" % CyGame().getSymbolID(FontSymbols.DEFENSE_CHAR)) + "</font>", (50 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Production Column
				screen.setTableColumnHeader("CityListBackground", 19, "<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_PRODUCING", ()) + "</font>", (95 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Liberate Column
				screen.setTableColumnHeader("CityListBackground", 20, "", (25 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Stop Growth Column
				screen.setTableColumnHeader("CityListBackground", 21, "<font=2>" + localText.getText("TXT_KEY_DOM_ADVISOR_GROWTH1", ()) + "</font>", (90 * self.nTableWidth) / self.nNormalizedTableWidth)

		def updateTable(self, pLoopCity, i):

				screen = self.getScreen()

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Population
				screen.setTableInt("CityListBackground", 2, i, unicode(pLoopCity.getPopulation()), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Religions
				iBuildingCity = gc.getInfoTypeForString("BUILDING_STADT")
				if pLoopCity.getPopulation() > 11: iAnz2 = 3
				elif pLoopCity.getNumRealBuilding(iBuildingCity): iAnz2 = 2
				else: iAnz2 = 1

				iAnz1 = 0
				for j in range(gc.getNumReligionInfos()):
					if pLoopCity.isHasReligion(j): iAnz1 += 1

				text = u"%d/%d" % (iAnz1, iAnz2) # Limit bei CityStatus
				#if  iAnz1 == iAnz2: text = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + text + localText.getText("TXT_KEY_COLOR_REVERT", ())
				if iAnz1 > iAnz2: text = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + text + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 3, i, text, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Cultivation status
				iAnz1 = PAE_Cultivation.getCityCultivatedBonuses(pLoopCity,0)
				iAnz2 = PAE_Cultivation.getCityCultivationAmount(pLoopCity,0)
				text = u"%d/%d" % (iAnz1, iAnz2) # Limit bei CityStatus
				if iAnz1 < iAnz2:
					text = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + text + localText.getText("TXT_KEY_COLOR_REVERT", ())
				#text = u"%d" % PAE_Cultivation.getCityCultivatedBonuses(pLoopCity, -1)
				screen.setTableInt("CityListBackground", 4, i, text, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Settled Slaves
				iCitySlaves1 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE"))
				iCitySlaves2 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD"))
				iCitySlaves3 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD"))
				text = u"%d/%d/%d" % (iCitySlaves1, iCitySlaves2, iCitySlaves3)
				screen.setTableInt("CityListBackground", 5, i, text, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Settled Gladiators
				iCityGlads = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GLADIATOR"))
				screen.setTableInt("CityListBackground", 6, i, unicode(iCityGlads), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Happiness
				iNetHappy = pLoopCity.happyLevel() - pLoopCity.unhappyLevel(0)
				szText = unicode(iNetHappy)
				if iNetHappy > 0:
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				elif iNetHappy < 0:
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 7, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Health
				iNetHealth = pLoopCity.goodHealth() - pLoopCity.badHealth(0)
				szText = unicode(iNetHealth)
				if iNetHealth > 0:
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				elif iNetHealth < 0:
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 8, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Food status
				iNetFood = pLoopCity.foodDifference(True)

				# PAE city supply
				#pCityPlot = gc.getMap().plot( pLoopCity.getX(), pLoopCity.getY() )
				#iCityMaintainUnits = (pCityPlot.getNumDefenders(pLoopCity.getOwner()) - (pLoopCity.getPopulation() * 2)) / 2
				#if iCityMaintainUnits > 0: iNetFood -= iCityMaintainUnits

				szText = unicode(iNetFood)
				if iNetFood > 0:
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				elif iNetFood < 0:
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 9, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Production status
				screen.setTableInt("CityListBackground", 10, i, unicode(pLoopCity.getYieldRate(YieldTypes.YIELD_PRODUCTION)), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Gold and Maintainance
				iGold = pLoopCity.getCommerceRate(CommerceTypes.COMMERCE_GOLD)
				iMaintenance = pLoopCity.getMaintenance()

				# Gold status
				if iGold > iMaintenance:
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + unicode(iGold-iMaintenance) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + unicode(iGold-iMaintenance) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 11, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Maintenance
				if iMaintenance > iGold:
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + unicode(iMaintenance) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = unicode(iMaintenance)
				screen.setTableInt("CityListBackground", 12, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Science rate
				screen.setTableInt("CityListBackground", 13, i, unicode(pLoopCity.getCommerceRate(CommerceTypes.COMMERCE_RESEARCH)), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Espionage rate
				screen.setTableInt("CityListBackground", 14, i, unicode(pLoopCity.getCommerceRate(CommerceTypes.COMMERCE_ESPIONAGE)), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Culture status
				szCulture = unicode(pLoopCity.getCommerceRate(CommerceTypes.COMMERCE_CULTURE))
				iCultureTimes100 = pLoopCity.getCultureTimes100(CyGame().getActivePlayer())
				iCultureRateTimes100 = pLoopCity.getCommerceRateTimes100(CommerceTypes.COMMERCE_CULTURE)
				if iCultureRateTimes100 > 0:
						iCultureLeftTimes100 = 100 * pLoopCity.getCultureThreshold() - iCultureTimes100
						if iCultureLeftTimes100 > 0:
								szCulture += u" (" + unicode((iCultureLeftTimes100 + iCultureRateTimes100 - 1) / iCultureRateTimes100) + u")"

				screen.setTableInt("CityListBackground", 15, i, szCulture, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Trade
				screen.setTableInt("CityListBackground", 16, i, unicode(pLoopCity.getTradeYield(YieldTypes.YIELD_COMMERCE)), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Great Person
				iGreatPersonRate = pLoopCity.getGreatPeopleRate()
				szGreatPerson = unicode(iGreatPersonRate)
				if iGreatPersonRate > 0:
						iGPPLeft = gc.getPlayer(gc.getGame().getActivePlayer()).greatPeopleThreshold(False) - pLoopCity.getGreatPeopleProgress()
						if iGPPLeft > 0:
								iTurnsLeft = iGPPLeft / pLoopCity.getGreatPeopleRate()
								if iTurnsLeft * pLoopCity.getGreatPeopleRate() < iGPPLeft:
										iTurnsLeft += 1
								szGreatPerson += u" (" + unicode(iTurnsLeft) + u")"

				screen.setTableInt("CityListBackground", 17, i, szGreatPerson, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Garrison, PAE 7.24 daneben Loyalitaet: gruen ab 50, darunter rot
				iLoyalty = PAE_City.getLoyalty(pLoopCity)[0]
				if iLoyalty >= 50:
						iState = 3
				else:
						iState = 2
				szText = unicode(pLoopCity.plot().getNumDefenders(pLoopCity.getOwner())) + u" " + self.getDangerText(u"(%d%%)" % iLoyalty, iState)
				screen.setTableInt("CityListBackground", 18, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Producing
				screen.setTableText("CityListBackground", 19, i, pLoopCity.getProductionName() + " (" + str(pLoopCity.getGeneralProductionTurnsLeft()) + ")",
														"", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				szText = u""
				# Capital
				if pLoopCity.isCapital():
						szText += u"%c" % CyGame().getSymbolID(FontSymbols.STAR_CHAR)
				# Provincial Palace
				if pLoopCity.isGovernmentCenter():
						szText += u"%c" % CyGame().getSymbolID(FontSymbols.SILVER_STAR_CHAR)
				# City riot / civil war
				if pLoopCity.getOccupationTimer():
						szText += u"%c" % CyGame().getSymbolID(FontSymbols.OCCUPATION_CHAR)
				# Liberation
				if pLoopCity.getLiberationPlayer(False) != -1:
						szText += u"%c" % CyGame().getSymbolID(FontSymbols.MAP_CHAR)
				# Olympic Games
				if pLoopCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_OLYMPIONIKE")):
						szText += u"%c" % gc.getReligionInfo(gc.getInfoTypeForString("RELIGION_GREEK")).getChar()
				# Thing meetings
				if pLoopCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_THING_CITY")):
						szText += u"%c" % gc.getReligionInfo(gc.getInfoTypeForString("RELIGION_NORDIC")).getChar()

				screen.setTableText("CityListBackground", 20, i, szText, "", WidgetTypes.WIDGET_GENERAL, 749, 20, CvUtil.FONT_LEFT_JUSTIFY)

				screen.setTableText("CityListBackground", 21, i, self.getGrowthText(pLoopCity), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

		# PAE: City Growth (Stadtwachstum): aktiv/active or inaktiv/inactive (Seite 1 und 7)
		def getGrowthText(self, pLoopCity):
				if (pLoopCity.AI_isEmphasize(5)):
						szText = localText.getText("TXT_KEY_DOM_ADVISOR_GROWTH2", ())
						szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = localText.getText("TXT_KEY_DOM_ADVISOR_GROWTH3", ())
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
						if pLoopCity.foodDifference(True) <= 0:
								szText += u" (0)"
						else:
								szText += u" (%d)" % int(float(pLoopCity.growthThreshold()) / float(pLoopCity.foodDifference(True)))
				return szText

		# ################### PAGE 2 ###### Slave Buildings ##########

		def drawHeaders2(self):

				ButtonSize = 46
				ButtonY = 12
				# PAE 7.24 17 Spalten in die Tabellenbreite einpassen, mindestens Buttonbreite
				iColsWidth = self.nTableWidth - (20 * self.nTableWidth) / self.nNormalizedTableWidth - (120 * self.nTableWidth) / self.nNormalizedTableWidth - 15
				ColWidth = max(iColsWidth / 17, ButtonSize)
				MarginX = ColWidth
				# PAE 7.19.2: Buttons mittig ueber den Spalten, Tabelle beginnt bei X 78
				ButtonX = 78 + (20 * self.nTableWidth) / self.nNormalizedTableWidth + (120 * self.nTableWidth) / self.nNormalizedTableWidth + ColWidth + (ColWidth - ButtonSize) / 2
				
				player = gc.getPlayer(gc.getGame().getActivePlayer())
				pTeam = gc.getTeam(player.getTeam())

				# Get the screen and the player
				screen = self.getScreen()

				# OBEN (header)
				szText = localText.getText("TXT_KEY_DOMESTIC_ADVISOR_AVAILABLE_SLAVES", (player.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_SLAVE")), ))
				screen.setLabel(self.getNextWidgetName(), "Background", u"<font=3>" + szText + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, 30, 0, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_MILITARY_SCREEN).getActionInfoIndex(), -1)

				# UNTEN (bottom)
				#Sterberate
				screen.setText(self.getNextWidgetName(), "Background", u"<font=3>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_STERBERATE_SLAVES", ()).upper() + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, self.nScreenHeight - 65, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_CIVILOPEDIA).getActionInfoIndex(), -1)

				# Haussklaven
				iChance = 4
				bTech0 = False
				bTech1 = False
				bTech2 = False
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_PATRONAT")):
					iChance -= 2
					bTech1 = True
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
					iChance -= 1
					bTech2 = True
				if not bTech1 and not bTech2:
					bTech0 = True
				szText = u"<font=3>" + localText.getText("TXT_KEY_UNIT_SLAVE_HAUS", ()) + (u": %s%%</font>" % str(iChance))
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 200, self.nScreenHeight - 85, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				screen.addPanel(self.getNextWidgetName(), u"", u"", True, False, 200, self.nScreenHeight-66, 220, 56, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				szText = u""
				if bTech0: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_WORLD_STANDARD", ()) + u": 4%</font>"
				if bTech0: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 200, self.nScreenHeight - 60, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				szText = u""
				if bTech1: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_PATRONAT", ()) + u": -2%</font>"
				if bTech1: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 200, self.nScreenHeight - 44, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				szText = u""
				if bTech2: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_SKLAVENRECHTE", ()) + u": -1%</font>"
				if bTech2: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 200, self.nScreenHeight - 28, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				# Feldsklaven
				iChance = 6
				bTech0 = False
				bTech1 = False
				bTech2 = False
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_EISENPFLUG")):
					iChance -= 3
					bTech1 = True
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
					iChance -= 1
					bTech2 = True
				if not bTech1 and not bTech2:
					bTech0 = True
				szText = u"<font=3>" + localText.getText("TXT_KEY_UNIT_SLAVE_FOOD", ()) + (u": %s%%</font>" % str(iChance))
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 430, self.nScreenHeight - 85, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				screen.addPanel(self.getNextWidgetName(), u"", u"", True, False, 430, self.nScreenHeight-66, 220, 56, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				szText = u""
				if bTech0: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_WORLD_STANDARD", ()) + u": 6%</font>"
				if bTech0: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 430, self.nScreenHeight - 60, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				szText = u""
				if bTech1: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_EISENPFLUG", ()) + u": -3%</font>"
				if bTech1: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 430, self.nScreenHeight - 44, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				szText = u""
				if bTech2: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_SKLAVENRECHTE", ()) + u": -1%</font>"
				if bTech2: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 430, self.nScreenHeight - 28, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				# Bergwerksklaven
				iChance = 8
				bTech0 = False
				bTech1 = False
				bTech2 = False
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MECHANIK")):
					iChance -= 4
					bTech1 = True
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_SKLAVENRECHTE")):
					iChance -= 1
					bTech2 = True
				if not bTech1 and not bTech2:
					bTech0 = True
				szText = u"<font=3>" + localText.getText("TXT_KEY_UNIT_SLAVE_PROD", ()) + (u": %s%%</font>" % str(iChance))
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 85, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				screen.addPanel(self.getNextWidgetName(), u"", u"", True, False, 660, self.nScreenHeight-66, 220, 56, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				szText = u""
				if bTech0: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_WORLD_STANDARD", ()) + u": 8%</font>"
				if bTech0: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 60, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				szText = u""
				if bTech1: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_MECHANIK", ()) + u": -4%</font>"
				if bTech1: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 44, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				szText = u""
				if bTech2: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_SKLAVENRECHTE", ()) + u": -1%</font>"
				if bTech2: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 28, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				# Gebäudesklaven
				iChance = 6
				bTech0 = False
				bTech1 = False
				bTech2 = False
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_MEDICINE3")):
					iChance -= 2
					bTech1 = True
				if pTeam.isHasTech(gc.getInfoTypeForString("TECH_ANATOMIE")):
					iChance -= 2
					bTech2 = True
				if not bTech1 and not bTech2:
					bTech0 = True
				szText = u"<font=3>" + localText.getText("TXT_KEY_UNIT_SLAVE_BUILDING", ()) + (u": %s%%</font>" % str(iChance))
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 890, self.nScreenHeight - 85, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				screen.addPanel(self.getNextWidgetName(), u"", u"", True, False, 890, self.nScreenHeight-66, 220, 56, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				szText = u""
				if bTech0: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_WORLD_STANDARD", ()) + u": 6%</font>"
				if bTech0: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 890, self.nScreenHeight - 60, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				szText = u""
				if bTech1: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_MEDICINE3", ()) + u": -2%</font>"
				if bTech1: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 890, self.nScreenHeight - 44, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)

				szText = u""
				if bTech2: szText += localText.getText("[COLOR_POSITIVE_TEXT]", ())
				szText += u"<font=2>" + localText.getText("TXT_KEY_TRADE_TECH", ()) + u" " + localText.getText("TXT_KEY_TECH_ANATOMIE", ()) + u": -2%</font>"
				if bTech2: szText += localText.getText("[COLOR_REVERT]", ())
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 890, self.nScreenHeight - 28, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_TECH_CHOOSER).getActionInfoIndex(), -1)


				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# City name
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Population
				screen.setTableColumnHeader("CityListBackground", 2, "<font=2>" + u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR) + "</font>", ColWidth)

				# Field slaves
				iData = gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD")
				screen.setImageButton(self.getNextWidgetName(), gc.getSpecialistInfo(iData).getButton(), ButtonX, ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_SPECIALIST, iData, 1)
				screen.setTableColumnHeader("CityListBackground", 3, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_FOOD).getChar()) + "</font>", ColWidth)

				# Mine slaves
				iData = gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD")
				screen.setImageButton(self.getNextWidgetName(), gc.getSpecialistInfo(iData).getButton(), ButtonX+MarginX*1,
															ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_SPECIALIST, iData, 2)
				screen.setTableColumnHeader("CityListBackground", 4, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_PRODUCTION).getChar()) + "</font>", ColWidth)

				# House slaves
				iData = gc.getInfoTypeForString("SPECIALIST_SLAVE")
				screen.setImageButton(self.getNextWidgetName(), gc.getSpecialistInfo(iData).getButton(), ButtonX+MarginX*2,
															ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_SPECIALIST, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 5, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_RESEARCH).getChar()) + "</font>", ColWidth)

				# Gladiators
				iData = gc.getInfoTypeForString("SPECIALIST_GLADIATOR")
				screen.setImageButton(self.getNextWidgetName(), gc.getSpecialistInfo(iData).getButton(), ButtonX+MarginX*3,
															ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_SPECIALIST, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 6, "<font=2>" + u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_BRONZE")).getChar() + "</font>", ColWidth)

				# Slave market
				iData = gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*4, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 7, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar()) + "</font>", ColWidth)

				# Gladiatorenschule
				iData = gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*5, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 8, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)

				# Brotmanufaktur
				iData = gc.getInfoTypeForString("BUILDING_BROTMANUFAKTUR")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*6, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 9, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_FOOD).getChar()) + "</font>", ColWidth)

				# Manufaktur
				iData = gc.getInfoTypeForString("BUILDING_CORP3")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*7, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 10, "<font=2>" + (u"%c" % gc.getYieldInfo(YieldTypes.YIELD_PRODUCTION).getChar()) + "</font>", ColWidth)

				# PAE 7.24 Palace Library
				iData = gc.getInfoTypeForString("BUILDING_LIBRARY3")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*8, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 11, "<font=2>" + (u"+1%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_RESEARCH).getChar()) + "</font>", ColWidth)

				# School
				iData = gc.getInfoTypeForString("BUILDING_SCHULE")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*9, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 12, "<font=2>" + (u"+2%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_RESEARCH).getChar()) + "</font>", ColWidth)

				# Library
				iData = gc.getInfoTypeForString("BUILDING_LIBRARY")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*10, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 13, "<font=2>" + (u"+2%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_RESEARCH).getChar()) + "</font>", ColWidth)

				# Fire station
				iData = gc.getInfoTypeForString("BUILDING_FEUERWEHR")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*11, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 14, "<font=2>" + (u"%c" % CyGame().getSymbolID(FontSymbols.HAPPY_CHAR)) + "</font>", ColWidth)

				# Bordell
				iData = gc.getInfoTypeForString("BUILDING_BORDELL")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*12, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 15, "<font=2>" + (u"+2%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)

				# Theatre
				iData = gc.getInfoTypeForString("BUILDING_THEATER")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*13, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 16, "<font=2>" + (u"+2%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)

				# Temple slaves
				screen.setImageButton(self.getNextWidgetName(), "Art/Interface/Buttons/Buildings/Temple.dds", ButtonX+MarginX*14, ButtonY, 46, 46, WidgetTypes.WIDGET_GENERAL, -1, -1)
				# Trait Creative: 3 Kultur pro Sklave / 3 culture per slave
				if gc.getPlayer(CyGame().getActivePlayer()).hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")):
						screen.setTableColumnHeader("CityListBackground", 17, "<font=2>" + (u"+3%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)
				else:
						screen.setTableColumnHeader("CityListBackground", 17, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)

				# Palace slaves
				iData = gc.getInfoTypeForString("BUILDING_PALACE")
				screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*15, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
				screen.setTableColumnHeader("CityListBackground", 18, "<font=2>" + (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()) + "</font>", ColWidth)

		def updateTable2(self, pLoopCity, i):

				screen = self.getScreen()

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Population
				iPop = pLoopCity.getPopulation()
				screen.setTableInt("CityListBackground", 2, i, unicode(iPop), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Settled Slaves
				iCityGlads = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_GLADIATOR"))
				iCitySlaves1 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE"))
				iCitySlaves2 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD"))
				iCitySlaves3 = pLoopCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD"))

				iSumSlaves = iCityGlads + iCitySlaves1 + iCitySlaves2 + iCitySlaves3

				if iPop < iSumSlaves:
						szColor = localText.getText("TXT_KEY_COLOR_NEGATIVE", ())
				else:
						szColor = localText.getText("TXT_KEY_COLOR_POSITIVE", ())

				# Field slaves
				if iCitySlaves2:
						szText = u"%d" % iCitySlaves2
				else:
						szText = szColor + u"%d" % (iCitySlaves2) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 3, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
				# Mine slaves
				if iCitySlaves3:
						szText = u"%d" % iCitySlaves3
				else:
						szText = szColor + u"%d" % (iCitySlaves3) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 4, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
				# House slaves
				if iCitySlaves1:
						szText = u"%d" % iCitySlaves1
				else:
						szText = szColor + u"%d" % (iCitySlaves1) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 5, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
				# Gladiators
				if iCityGlads:
						szText = u"%d" % iCityGlads
				else:
						szText = szColor + u"%d" % (iCityGlads) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				screen.setTableInt("CityListBackground", 6, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Slave market
				if pLoopCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENMARKT")):
						szText = u"1"
				# Sklavenmarkt vormals BUILDING_STADT
				elif pLoopCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_KOLONIE")):
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = u""
				screen.setTableInt("CityListBackground", 7, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Gladiatorenschule
				if pLoopCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")):
						szText = u"1"
				elif pLoopCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_STADT")):
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = u""
				screen.setTableInt("CityListBackground", 8, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Brotmanufaktur
				eBuilding = gc.getInfoTypeForString("BUILDING_BROTMANUFAKTUR")
				szText = self.getTable2Value(pLoopCity, eBuilding, 3)
				screen.setTableInt("CityListBackground", 9, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Manufaktur
				eBuilding = gc.getInfoTypeForString("BUILDING_CORP3")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 10, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# PAE 7.24 Palace Library
				eBuilding = gc.getInfoTypeForString("BUILDING_LIBRARY3")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 11, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# School
				eBuilding = gc.getInfoTypeForString("BUILDING_SCHULE")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 12, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Library
				eBuilding = gc.getInfoTypeForString("BUILDING_LIBRARY")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 13, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Fire station
				eBuilding = gc.getInfoTypeForString("BUILDING_FEUERWEHR")
				szText = self.getTable2Value(pLoopCity, eBuilding, 3)
				screen.setTableInt("CityListBackground", 14, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Bordell
				eBuilding = gc.getInfoTypeForString("BUILDING_BORDELL")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 15, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Theatre
				eBuilding = gc.getInfoTypeForString("BUILDING_THEATER")
				szText = self.getTable2Value(pLoopCity, eBuilding, 5)
				screen.setTableInt("CityListBackground", 16, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Temple slaves
				iCulture = 0
				bTemple = False
				# Trait Creative: 3 Kultur pro Sklave / 3 culture per slave
				if gc.getPlayer(pLoopCity.getOwner()).hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")):
						iCultureSlave = 3
				else:
						iCultureSlave = 1
				Temples = self.getTemples()
				for iTemple in Temples:
						if pLoopCity.getNumRealBuilding(iTemple):
								bTemple = True
								eBuildingClass = gc.getBuildingInfo(iTemple).getBuildingClassType()
								iTempleCulture = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_CULTURE)
								if iTempleCulture > 2:
										iCulture += (pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_CULTURE) - 2) / iCultureSlave

				if iCulture:
						szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + (u"%d" % iCulture) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				elif bTemple:
						szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = u""
				screen.setTableInt("CityListBackground", 17, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Palace slaves
				eBuilding = gc.getInfoTypeForString("BUILDING_PALACE")
				if pLoopCity.getNumRealBuilding(eBuilding):
						eBuildingClass = gc.getBuildingInfo(eBuilding).getBuildingClassType()
						iCulture = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_CULTURE)
						if iCulture > 4:
								szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + (u"%d" % (iCulture-4)) + localText.getText("TXT_KEY_COLOR_REVERT", ())
						else:
								szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						szText = u""
				screen.setTableInt("CityListBackground", 18, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

		def getTable2Value(self, pLoopCity, eBuilding, iMax):

				if pLoopCity.getNumRealBuilding(eBuilding):
						eBuildingClass = gc.getBuildingInfo(eBuilding).getBuildingClassType()
						iValue = 0
						if eBuilding == gc.getInfoTypeForString("BUILDING_BROTMANUFAKTUR"):
								iValue = pLoopCity.getBuildingYieldChange(eBuildingClass, YieldTypes.YIELD_FOOD)
						elif eBuilding == gc.getInfoTypeForString("BUILDING_CORP3"):
								iValue = pLoopCity.getBuildingYieldChange(eBuildingClass, YieldTypes.YIELD_PRODUCTION)
						elif eBuilding == gc.getInfoTypeForString("BUILDING_LIBRARY"):
								iValue = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_RESEARCH) / 2
						# PAE 7.24
						elif eBuilding == gc.getInfoTypeForString("BUILDING_LIBRARY3"):
								iValue = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_RESEARCH)
						elif eBuilding == gc.getInfoTypeForString("BUILDING_SCHULE"):
								iValue = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_RESEARCH) / 2
						elif eBuilding == gc.getInfoTypeForString("BUILDING_FEUERWEHR"):
								iValue = pLoopCity.getBuildingHappyChange(eBuildingClass)
						elif eBuilding == gc.getInfoTypeForString("BUILDING_BORDELL"):
								iValue = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_CULTURE) / 2
						elif eBuilding == gc.getInfoTypeForString("BUILDING_THEATER"):
								iValue = pLoopCity.getBuildingCommerceChange(eBuildingClass, CommerceTypes.COMMERCE_CULTURE) / 2

						if iValue == iMax:
								return u"%d/%d" % (iValue, iMax)
						else:
								return localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + (u"%d/%d" % (iValue, iMax)) + localText.getText("TXT_KEY_COLOR_REVERT", ())

				elif pLoopCity.canConstruct(eBuilding, False, False, False):
						return localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + (u"0/%d" % iMax) + localText.getText("TXT_KEY_COLOR_REVERT", ())
				else:
						# return u"0/%d" % iMax
						return u""

		def getTemples(self):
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

		# ################### PAGE 3 ##### Cultivation ###########

		def drawHeaders3(self):

				ButtonSize = 46
				ButtonY = 12
				MarginX = (44 * self.nTableWidth) / self.nNormalizedTableWidth
				ColWidth = (44 * self.nTableWidth) / self.nNormalizedTableWidth
				# PAE 7.19.2: Buttons mittig ueber den Spalten, Tabelle beginnt bei X 78
				ButtonX = 78 + (20 * self.nTableWidth) / self.nNormalizedTableWidth + (170 * self.nTableWidth) / self.nNormalizedTableWidth + (ColWidth - ButtonSize) / 2

				# Get the screen and the player
				screen = self.getScreen()

				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Name Column
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (170 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Bonus buttons and Cultivation status
				j = 0
				List = self.getBonuses()
				for eBonus in List:
						screen.setImageButton(self.getNextWidgetName(), gc.getBonusInfo(eBonus).getButton(), ButtonX+MarginX*j, ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, eBonus, 1)
						screen.setTableColumnHeader("CityListBackground", 2+j, "<font=2>" + (u"%c" % gc.getBonusInfo(eBonus).getChar()) + "</font>", ColWidth)
						j += 1

				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE = "Legende"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_1 = "Weiß: [COLOR_BUILDING_TEXT]Die Ressource ist bei der Stadt verbreitet[COLOR_REVERT]"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_2 = "[COLOR_BUILDING_TEXT]Grau: Die Ressource kann derzeit nicht verbreitet werden[COLOR_REVERT]"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_3 = "[COLOR_POSITIVE_TEXT]Grün[COLOR_REVERT]: [COLOR_BUILDING_TEXT]Die Ressource kann verbreitet werden und ist im Handelsnetz verfügbar[COLOR_REVERT]"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_4 = "[COLOR_NEGATIVE_TEXT]Rot[COLOR_REVERT]: [COLOR_BUILDING_TEXT]Die Ressource kann verbreitet werden, ist aber nicht im Handelsnetz verfügbar[COLOR_REVERT]"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_5 = "[COLOR_HIGHLIGHT_TEXT]x/y[COLOR_REVERT]: [COLOR_BUILDING_TEXT]Diese Ressourcen sind voneinander abhängig. Es können maximal y dieser Ressourcen um die Stadt verbreitet werden (je nach Stadtgröße: 3,6,12,20).[COLOR_REVERT]"
				#TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_6 = "[COLOR_HIGHLIGHT_TEXT]Kein Wert[COLOR_REVERT]: [COLOR_BUILDING_TEXT]Die Ressource kann überhaupt nicht verbreitet werden (kein geeignetes Terrain)[COLOR_REVERT]"

				# UNTEN (Bottom)
				# Legende
				screen.setText(self.getNextWidgetName(), "Background", u"<font=3>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE", ()).upper() + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, self.nScreenHeight - 85, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_CIVILOPEDIA).getActionInfoIndex(), -1)

				screen.addPanel(self.getNextWidgetName(), u"", u"", True, False, 180, self.nScreenHeight-86, self.nScreenWidth-400, 76, PanelStyles.PANEL_STYLE_MAIN_BLACK25)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_1", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 190, self.nScreenHeight - 80, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_2", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 190, self.nScreenHeight - 64, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_3", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 80, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_4", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 660, self.nScreenHeight - 64, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_5", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 190, self.nScreenHeight - 48, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				szText = u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_6", ()) + u"</font>"
				screen.setText(self.getNextWidgetName(), "Background", szText, CvUtil.FONT_LEFT_JUSTIFY, 190, self.nScreenHeight - 32, -0.1, FontTypes.MENU_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)


		def updateTable3(self, pLoopCity, i):

				screen = self.getScreen()

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				BonusClasses = [
						gc.getInfoTypeForString("BONUSCLASS_GRAIN"),
						gc.getInfoTypeForString("BONUSCLASS_LIVESTOCK")
				]
				j = 0
				List = self.getBonuses()
				for eBonus in List:
						iAnz = PAE_Cultivation.isCityHasBonus(pLoopCity, eBonus)
						# Getreide und Vieh
						if gc.getBonusInfo(eBonus).getBonusClassType() in BonusClasses:
								#PossiblePlots = PAE_Cultivation.getCityCultivatablePlots(pLoopCity, eBonus)
								#iMax = PAE_Cultivation.getCityCultivationAmount(pLoopCity,0)

								# PAE VII: Anzeige nur 1x Bonus pro Stadt
								if iAnz:
										szText = u"%d/%d" % (iAnz,1)
								elif PAE_Cultivation._isCityCultivationPossible(pLoopCity, 0):
										if gc.getPlayer(pLoopCity.getOwner()).hasBonus(eBonus):
												szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"%d/%d" % (0,1) + localText.getText("TXT_KEY_COLOR_REVERT", ())
										else:
												szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + u"%d/%d" % (0,1) + localText.getText("TXT_KEY_COLOR_REVERT", ())
								else:
										szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + u"%d/%d" % (0,1) + localText.getText("TXT_KEY_COLOR_REVERT", ())

								# PAE VI: Anzeige Anzahl/Max
								"""
								if PAE_Cultivation._isCityCultivationPossible(pLoopCity, 0):
										iMax = min(iMax, len(PossiblePlots))
										if iAnz == 0 and iMax == 0:
												szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + (u"%d/%d" % (iAnz,iMax)) + localText.getText("TXT_KEY_COLOR_REVERT", ())
										elif iAnz >= iMax:
												szText = u"%d/%d" % (iAnz,1)
										else:
												if gc.getPlayer(pLoopCity.getOwner()).hasBonus(eBonus):
														szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + (u"%d/%d" % (iAnz,iMax)) + localText.getText("TXT_KEY_COLOR_REVERT", ())
												else:
														szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + (u"%d/%d" % (iAnz,iMax)) + localText.getText("TXT_KEY_COLOR_REVERT", ())
								elif iAnz:
										szText = u"%d/%d" % (iAnz,iMax)
								else:
										szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + (u"%d/%d" % (iAnz,iMax)) + localText.getText("TXT_KEY_COLOR_REVERT", ())
								"""

						# der Rest
						elif iAnz:
								szText = u"%d" % iAnz
						else:
								PossiblePlots = PAE_Cultivation.getCityCultivatablePlots(pLoopCity, eBonus)
								if PossiblePlots:
										if gc.getPlayer(pLoopCity.getOwner()).hasBonus(eBonus):
												szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
										else:
												szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
								else:
										szText = u""

						screen.setTableInt("CityListBackground", 2+j, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
						j += 1

		def getBonuses(self):
				BonusClasses = [
						gc.getInfoTypeForString("BONUSCLASS_GRAIN"),
						gc.getInfoTypeForString("BONUSCLASS_LIVESTOCK"),
						gc.getInfoTypeForString("BONUSCLASS_PLANTATION")
				]
				Bonuses = []
				Bonuses.append(gc.getInfoTypeForString("BONUS_ESEL"))
				Bonuses.append(gc.getInfoTypeForString("BONUS_HORSE"))
				Bonuses.append(gc.getInfoTypeForString("BONUS_CAMEL"))
				for eBonus in range(gc.getNumBonusInfos()):
						if gc.getBonusInfo(eBonus).getBonusClassType() in BonusClasses:
								Bonuses.append(eBonus)
				Bonuses.append(gc.getInfoTypeForString("BONUS_CRAB"))
				Bonuses.append(gc.getInfoTypeForString("BONUS_CLAM"))
				return Bonuses

		# ################### PAGE 4 ####### Specialists #############

		def drawHeaders4(self):

				ButtonSize = 46
				ButtonY = 12
				MarginX = (40 * self.nTableWidth) / self.nNormalizedTableWidth
				ColWidth = (40 * self.nTableWidth) / self.nNormalizedTableWidth
				# PAE 7.19.2: Buttons mittig ueber den Spalten, Tabelle beginnt bei X 78
				ButtonX = 78 + (20 * self.nTableWidth) / self.nNormalizedTableWidth + (120 * self.nTableWidth) / self.nNormalizedTableWidth + ColWidth - 10 + (ColWidth - ButtonSize) / 2

				# Get the screen and the player
				screen = self.getScreen()

				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Name Column
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Population Column
				screen.setTableColumnHeader("CityListBackground", 2, "<font=2>" + u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR) + "</font>", ColWidth-10)

				# Specialists
				for iData in range(gc.getNumSpecialistInfos()):
						# if (gc.getSpecialistInfo(iData).isVisible()):
						screen.setImageButton(self.getNextWidgetName(), gc.getSpecialistInfo(iData).getButton(), ButtonX+MarginX*iData,
																	ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_SPECIALIST, iData, 1)
						szText = u""
						for i in range(YieldTypes.NUM_YIELD_TYPES):
								iNum = gc.getSpecialistInfo(iData).getYieldChange(i)
								if iNum:
										if iNum > 1:
												szText += u"%d%c" % (iNum, gc.getYieldInfo(i).getChar())
										else:
												szText += u"%c" % (gc.getYieldInfo(i).getChar())
						for i in range(CommerceTypes.NUM_COMMERCE_TYPES):
								iNum = gc.getSpecialistInfo(iData).getCommerceChange(i)
								if iNum:
										if iNum > 1:
												szText += u"%d%c" % (iNum, gc.getCommerceInfo(i).getChar())
										else:
												szText += u"%c" % (gc.getCommerceInfo(i).getChar())
						if gc.getSpecialistInfo(iData).getExperience():
								szText += u"%c" % gc.getBonusInfo(gc.getInfoTypeForString("BONUS_BRONZE")).getChar()

						screen.setTableColumnHeader("CityListBackground", 3+iData, "<font=2>" + szText + "</font>", ColWidth)

		def updateTable4(self, pLoopCity, i):

				screen = self.getScreen()

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Population
				screen.setTableInt("CityListBackground", 2, i, unicode(pLoopCity.getPopulation()), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Specialists
				for iData in range(gc.getNumSpecialistInfos()):
						iMax = pLoopCity.getMaxSpecialistCount(iData)
						if pLoopCity.getFreeSpecialistCount(iData):
								szText = u"%d" % (pLoopCity.getSpecialistCount(iData) + pLoopCity.getFreeSpecialistCount(iData))
						elif iMax == 0:
								szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + u"0/0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
						else:
								szText = u"%d/%d" % (pLoopCity.getSpecialistCount(iData) + pLoopCity.getFreeSpecialistCount(iData), iMax)
						screen.setTableInt("CityListBackground", 3+iData, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)


		# ################### PAGE 5 ###### Great Generals ############

		def drawHeaders5(self):

				ButtonSize = 46
				ButtonY = 12
				# PAE 7.21: 10 Spalten fuellen die Tabellenbreite
				ColWidth = self.getFillColWidth(10)
				MarginX = ColWidth
				# PAE 7.19.2: Buttons mittig ueber den Spalten, Tabelle beginnt bei X 78
				ButtonX = 78 + (20 * self.nTableWidth) / self.nNormalizedTableWidth + (120 * self.nTableWidth) / self.nNormalizedTableWidth + ColWidth + (ColWidth - ButtonSize) / 2

				player = gc.getPlayer(gc.getGame().getActivePlayer())

				# Get the screen and the player
				screen = self.getScreen()

				szText = localText.getText("TXT_KEY_DOMESTIC_ADVISOR_AVAILABLE_GENERALS", (player.getUnitClassCount(gc.getInfoTypeForString("UNITCLASS_GREAT_GENERAL")), ))
				screen.setLabel(self.getNextWidgetName(), "Background", u"<font=3>" + szText + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, 30, 0, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_MILITARY_SCREEN).getActionInfoIndex(), -1)

				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# City name
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Population
				screen.setTableColumnHeader("CityListBackground", 2, "<font=2>" + u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR) + "</font>", ColWidth)

				# Buildings
				List = [
						gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationBuildings(gc.getInfoTypeForString("BUILDINGCLASS_HEROIC_EPIC")),
						gc.getInfoTypeForString("BUILDING_MILITARY_ACADEMY"),
						gc.getInfoTypeForString("BUILDING_SIEGESSTELE"),
						gc.getInfoTypeForString("BUILDING_SIEGESTEMPEL"),
						gc.getInfoTypeForString("BUILDING_SIEGESSTATUE"),
						gc.getInfoTypeForString("BUILDING_SIEGESSAEULE"),
						gc.getInfoTypeForString("BUILDING_ELEPHANTMONUMENT"),
						gc.getInfoTypeForString("BUILDING_TRIUMPH"),
						gc.getInfoTypeForString("BUILDING_ROMAN_SHRINE")
				]
				n = 0
				for iData in List:
						eBuildingClass = gc.getBuildingInfo(iData).getBuildingClassType()
						screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*n, ButtonY, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
						szText = u"<font=2>"
						if gc.getBuildingInfo(iData).getHappiness():
								szText += (u"+%d%c" % (gc.getBuildingInfo(iData).getHappiness(), CyGame().getSymbolID(FontSymbols.HAPPY_CHAR)))
						if gc.getBuildingInfo(iData).getObsoleteSafeCommerceChange(CommerceTypes.COMMERCE_CULTURE):
								szText += (u"+%d%c" % (gc.getBuildingInfo(iData).getObsoleteSafeCommerceChange(CommerceTypes.COMMERCE_CULTURE), gc.getCommerceInfo(CommerceTypes.COMMERCE_CULTURE).getChar()))
						szText += "</font>"
						screen.setTableColumnHeader("CityListBackground", 3+n, szText, ColWidth)
						n += 1

				Units = []
				(loopUnit, iter) = player.firstUnit(False)
				while(loopUnit):
						if loopUnit.getUnitClassType() == gc.getInfoTypeForString("UNITCLASS_GREAT_GENERAL"):
								Units.append(loopUnit)
						(loopUnit, iter) = player.nextUnit(iter, False)

				# PAE Untere Buttons (UNITS)
				n = 60
				iRange = min(len(Units),10)
				for i in range(iRange):
						screen.setImageButton(self.getNextWidgetName(), Units[i].getButton(), 80 + n*i, self.nScreenHeight - 60, 46, 46, WidgetTypes.WIDGET_GENERAL, 1, Units[i].getID())


		def updateTable5(self, pLoopCity, i):

				screen = self.getScreen()
				player = gc.getPlayer(gc.getGame().getActivePlayer())

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Population
				iPop = pLoopCity.getPopulation()
				screen.setTableInt("CityListBackground", 2, i, unicode(iPop), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Buildings
				List = [
						gc.getCivilizationInfo(player.getCivilizationType()).getCivilizationBuildings(gc.getInfoTypeForString("BUILDINGCLASS_HEROIC_EPIC")),
						gc.getInfoTypeForString("BUILDING_MILITARY_ACADEMY"),
						gc.getInfoTypeForString("BUILDING_SIEGESSTELE"),
						gc.getInfoTypeForString("BUILDING_SIEGESTEMPEL"),
						gc.getInfoTypeForString("BUILDING_SIEGESSTATUE"),
						gc.getInfoTypeForString("BUILDING_SIEGESSAEULE"),
						gc.getInfoTypeForString("BUILDING_ELEPHANTMONUMENT"),
						gc.getInfoTypeForString("BUILDING_TRIUMPH"),
						gc.getInfoTypeForString("BUILDING_ROMAN_SHRINE")
				]
				n = 0
				for iData in List:
						if pLoopCity.getNumRealBuilding(iData):
								szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"1" + localText.getText("TXT_KEY_COLOR_REVERT", ())
						elif iData == gc.getInfoTypeForString("BUILDING_SIEGESSTELE") or iData == gc.getInfoTypeForString("BUILDING_SIEGESTEMPEL"):
								szText = u""
						elif pLoopCity.canConstruct(iData,0,0,1):
								szText = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
						else:
								szText = u""
						screen.setTableInt("CityListBackground", 3+n, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)
						n += 1


		# ################### PAGE 6 ###################################

		# PAE 7.24 Ausbildungsgebaeude der Seite 6 fuer Kopf und Zeilen, Militaerakademie direkt vor den Ausbildungsstaetten
		# Volksgebaeude nur, wenn das eigene Volk sie bauen kann
		def getPromoBuildings(self):
				pCiv = gc.getCivilizationInfo(gc.getPlayer(gc.getGame().getActivePlayer()).getCivilizationType())
				lTypes = [
						"BUILDING_BARRACKS",
						"BUILDING_MILITARY_ACADEMY_SPARTA",
						"BUILDING_WARFT",
						"BUILDING_CELTIC_DUN",
						"BUILDING_VIKING_TRADING_POST",
						"BUILDING_STABLE_GOTHS",
						"BUILDING_JURTE",
						"BUILDING_PIRATENNEST",
						"BUILDING_FORGE_HORSE",
						"BUILDING_CIRCUS",
						"BUILDING_HIPPODROME",
						"BUILDING_MILITARY_ACADEMY",
						"BUILDING_PROMO_CITY_D",
						"BUILDING_PROMO_CITY_A",
						"BUILDING_PROMO_HILLS",
						"BUILDING_PROMO_PILLAGE",
						"BUILDING_PROMO_JUNGLE",
						"BUILDING_PROMO_SWAMP",
						"BUILDING_PROMO_FOREST",
						"BUILDING_PROMO_DESERT",
						"BUILDING_PROMO_NAVI"
				]
				lBuildings = []
				for szType in lTypes:
						eBuilding = gc.getInfoTypeForString(szType)
						if eBuilding != -1 and pCiv.getCivilizationBuildings(gc.getBuildingInfo(eBuilding).getBuildingClassType()) == eBuilding:
								lBuildings.append(eBuilding)
				return lBuildings

		def drawHeaders6(self):

				# Get the screen and the player
				screen = self.getScreen()

				ButtonY = 12
				# PAE 7.24 Spalten fuellen die Tabellenbreite: Bevoelkerung und Gebaeude
				# ohne Mindestbreite, bei schmalem Bildschirm werden die Buttons kleiner
				List = self.getPromoBuildings()
				iFixed = (20 * self.nTableWidth) / self.nNormalizedTableWidth + (120 * self.nTableWidth) / self.nNormalizedTableWidth
				ColWidth = (self.nTableWidth - iFixed - 15) / (len(List) + 1)
				ButtonSize = min(46, ColWidth - 2)
				MarginX = ColWidth
				# PAE 7.19.2: Buttons mittig ueber den Spalten, Tabelle beginnt bei X 78
				ButtonX = 78 + (20 * self.nTableWidth) / self.nNormalizedTableWidth + (120 * self.nTableWidth) / self.nNormalizedTableWidth + ColWidth + (ColWidth - ButtonSize) / 2

				player = gc.getPlayer(gc.getGame().getActivePlayer())

				# Available Building Promo Units
				LPromos = [
						gc.getInfoTypeForString("PROMOTION_CITY_GARRISON5"),
						gc.getInfoTypeForString("PROMOTION_CITY_RAIDER5"),
						gc.getInfoTypeForString("PROMOTION_GUERILLA5"),
						gc.getInfoTypeForString("PROMOTION_PILLAGE5"),
						gc.getInfoTypeForString("PROMOTION_JUNGLE5"),
						gc.getInfoTypeForString("PROMOTION_SUMPF5"),
						gc.getInfoTypeForString("PROMOTION_WOODSMAN5"),
						gc.getInfoTypeForString("PROMOTION_DESERT5"),
						gc.getInfoTypeForString("PROMOTION_NAVIGATION4")
				]
				Units = []
				iAnz = 0
				(loopUnit, iter) = player.firstUnit(False)
				while(loopUnit):
						for iPromo in LPromos:
								if loopUnit.isHasPromotion(iPromo):
										iAnz += 1
										Units.append(loopUnit)
										break
						(loopUnit, iter) = player.nextUnit(iter, False)

				# PAE Untere Buttons (UNITS)
				n = 60
				iRange = min(len(Units),10)
				for i in range(iRange):
						screen.setImageButton(self.getNextWidgetName(), Units[i].getButton(), 300 + n*i, self.nScreenHeight - 60, 46, 46, WidgetTypes.WIDGET_GENERAL, 1, Units[i].getID())

				szText = localText.getText("TXT_KEY_AVAILABLE_BUILDING_PROMO_UNITS", (iAnz, ))
				screen.setLabel(self.getNextWidgetName(), "Background", u"<font=3>" + szText + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, self.nScreenHeight - 60, 0, FontTypes.MENU_FONT, WidgetTypes.WIDGET_ACTION, gc.getControlInfo(ControlTypes.CONTROL_MILITARY_SCREEN).getActionInfoIndex(), -1)

				# Zoom to City
				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * self.nTableWidth) / self.nNormalizedTableWidth)

				# City name
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * self.nTableWidth) / self.nNormalizedTableWidth)

				# Population
				screen.setTableColumnHeader("CityListBackground", 2, "<font=2>" + u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR) + "</font>", ColWidth)

				# Buildings
				n = 0
				for iData in List:
						eBuildingClass = gc.getBuildingInfo(iData).getBuildingClassType()
						screen.setImageButton(self.getNextWidgetName(), gc.getBuildingInfo(iData).getButton(), ButtonX+MarginX*n, ButtonY, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, iData, -1)
						szText = u""
						screen.setTableColumnHeader("CityListBackground", 3+n, szText, ColWidth)
						n += 1


		def updateTable6(self, pLoopCity, i):

				screen = self.getScreen()
				player = gc.getPlayer(gc.getGame().getActivePlayer())

				# City status (button)
				buttonCityStatus = self.getButtonCityStatus(pLoopCity)

				# BTS: buttonCityStatus = ArtFileMgr.getInterfaceArtInfo("INTERFACE_BUTTONS_CITYSELECTION").getPath()
				screen.setTableText("CityListBackground", 0, i, "", buttonCityStatus, WidgetTypes.WIDGET_ZOOM_CITY, pLoopCity.getOwner(), pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# City Name
				szName = self.getCityName(pLoopCity)
				screen.setTableText("CityListBackground", 1, i, szName, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Population
				iPop = pLoopCity.getPopulation()
				screen.setTableInt("CityListBackground", 2, i, unicode(iPop), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Buildings
				List = self.getPromoBuildings()
				n = 0
				for iData in List:
						if pLoopCity.getNumRealBuilding(iData):
								szText = localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + u"1" + localText.getText("TXT_KEY_COLOR_REVERT", ())
						else:
								szText = localText.getText("TXT_KEY_COLOR_GRAY", ()) + u"0" + localText.getText("TXT_KEY_COLOR_REVERT", ())
						screen.setTableInt("CityListBackground", 3+n, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)
						n += 1


		# ################### PAGE 7 ###### Gefahren (PAE 7.21) ######

		def drawHeaders7(self):
				screen = self.getScreen()
				W = self.nTableWidth
				N = self.nNormalizedTableWidth
				lCols = [
						(u"", 20),
						(self.getNameHeader(), 120),
						(u"%c" % CyGame().getSymbolID(FontSymbols.ANGRY_POP_CHAR), 30),
						(localText.getText("TXT_KEY_DA_DANGER_REVOLT", ()), 110),
						# PAE 7.24 Loyalitaet der Stadt
						(localText.getText("TXT_KEY_PROMOTION_LOYALITAT", ()), 45),
						(u"%c" % CyGame().getSymbolID(FontSymbols.HAPPY_CHAR) + u"/" + u"%c" % CyGame().getSymbolID(FontSymbols.UNHAPPY_CHAR), 50),
						(u"%c" % CyGame().getSymbolID(FontSymbols.HEALTHY_CHAR) + u"/" + u"%c" % CyGame().getSymbolID(FontSymbols.UNHEALTHY_CHAR), 50),
						(u"%c " % CyGame().getSymbolID(FontSymbols.RELIGION_CHAR) + localText.getText("TXT_KEY_PEDIA_CATEGORY_RELIGION", ()), 60),
						(localText.getText("TXT_KEY_WB_STATE_RELIGION", ()), 60),
						(localText.getText("TXT_KEY_DA_DANGER_FOREIGN", ()), 70),
						(localText.getText("TXT_KEY_DA_DANGER_EMIGRATION", ()), 70),
						(localText.getText("TXT_KEY_DA_DANGER_FIRE", ()), 65),
						(localText.getText("TXT_KEY_DA_DANGER_SUPPLY", ()), 65),
						(u"%c " % CyGame().getSymbolID(FontSymbols.EATEN_FOOD_CHAR) + localText.getText("TXT_KEY_DA_DANGER_HUNGER", ()), 60),
						# PAE 7.24 Gegenspionage
						(u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_ESPIONAGE).getChar(), 35),
						(localText.getText("TXT_KEY_DOM_ADVISOR_GROWTH1", ()), 60)
				]
				# Buttons mittig ueber den Spalten: Spalte, Bild, Widget, Data1, Data2
				iUnitEmigrant = gc.getInfoTypeForString("UNIT_EMIGRANT")
				iUnitSupply = gc.getInfoTypeForString("UNIT_SUPPLY_WAGON")
				dButtons = {
						9: ("Art/Interface/Buttons/Process/ProcessCulture.dds", WidgetTypes.WIDGET_PEDIA_DESCRIPTION, CivilopediaPageTypes.CIVILOPEDIA_PAGE_CONCEPT, gc.getInfoTypeForString("CONCEPT_CITIES")),
						10: (gc.getUnitInfo(iUnitEmigrant).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_UNIT, iUnitEmigrant, -1),
						11: ("Art/Interface/Buttons/Actions/button_stadtbrand.dds", WidgetTypes.WIDGET_PEDIA_DESCRIPTION, CivilopediaPageTypes.CIVILOPEDIA_PAGE_CONCEPT, gc.getInfoTypeForString("CONCEPT_CITIES")),
						12: (gc.getUnitInfo(iUnitSupply).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_UNIT, iUnitSupply, -1)
				}
				ButtonSize = 46
				iX = 78
				for iCol in range(len(lCols)):
						szText, iWidth = lCols[iCol]
						iWidth = (iWidth * W) / N
						if szText:
								szText = u"<font=2>" + szText + u"</font>"
						screen.setTableColumnHeader("CityListBackground", iCol, szText, iWidth)
						if iCol in dButtons:
								szButton, eWidget, iData1, iData2 = dButtons[iCol]
								screen.setImageButton(self.getNextWidgetName(), szButton, iX + (iWidth - ButtonSize) / 2, 12, ButtonSize, ButtonSize, eWidget, iData1, iData2)
						iX += iWidth

		# Breite je Spalte, wenn iCols gleiche Spalten neben Status 20 und Name 120 die Tabelle fuellen
		# 15 Pixel Rand fuer den Rollbalken, nie schmaler als die alten 56
		def getFillColWidth(self, iCols):
				W = self.nTableWidth
				N = self.nNormalizedTableWidth
				iWidth = (W - (20 * W) / N - (120 * W) / N - 15) / iCols
				return max(iWidth, (56 * W) / N)

		# Text farbig: 0 grau, 1 orange, 2 rot, 3 gruen, sonst normal
		def getDangerText(self, szText, iState):
				if iState == 0:
						return localText.getText("TXT_KEY_COLOR_GRAY", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				if iState == 1:
						return localText.changeTextColor(szText, gc.getInfoTypeForString("COLOR_PLAYER_ORANGE_TEXT"))
				if iState == 3:
						return localText.getText("TXT_KEY_COLOR_POSITIVE", ()) + szText + localText.getText("TXT_KEY_COLOR_REVERT", ())
				if iState == 2:
						return localText.changeTextColor(szText, gc.getInfoTypeForString("COLOR_RED"))
				return szText

		# PAE 7.24 Text auf eine Breite in Pixel kuerzen
		def getFittingText(self, szText, iWidth):
				if CyInterface().determineWidth(szText) <= iWidth:
						return szText
				while szText and CyInterface().determineWidth(szText + u"...") > iWidth:
						szText = szText[:-1]
				return szText.rstrip() + u"..."

		def updateTable7(self, pLoopCity, i):
				screen = self.getScreen()
				iOwner = pLoopCity.getOwner()

				# City status (button), Name, Pop
				screen.setTableText("CityListBackground", 0, i, "", self.getButtonCityStatus(pLoopCity), WidgetTypes.WIDGET_ZOOM_CITY, iOwner, pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)
				screen.setTableText("CityListBackground", 1, i, self.getCityName(pLoopCity), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
				screen.setTableInt("CityListBackground", 2, i, unicode(pLoopCity.getPopulation()), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Revolte: gleicher Text wie der Balken im Stadtbildschirm, ohne Brand (eigene Spalte)
				szText, iState = PAE_City.getRevoltStatus(pLoopCity, False)
				# PAE 7.24 zu langer Text endet mit Punkten, der ganze Text steht im Mouseover
				szText = self.getFittingText(szText, (110 * self.nTableWidth) / self.nNormalizedTableWidth - 14)
				screen.setTableText("CityListBackground", 3, i, self.getDangerText(szText, iState), "", WidgetTypes.WIDGET_GENERAL, 88002, pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)

				# PAE 7.24 Loyalitaet wie der Balken im Stadtbildschirm: unter 25 rot Buergerkrieg, unter 50 orange Kapitulation
				iValue = PAE_City.getLoyalty(pLoopCity)[0]
				if iValue < 25:
						iState = 2
				elif iValue < 50:
						iState = 1
				else:
						iState = 3
				screen.setTableInt("CityListBackground", 4, i, self.getDangerText(u"%d%%" % iValue, iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Zufrieden/Unzufrieden und Gesund/Ungesund: gruen, orange wenn gleich, rot wenn schlechter
				self.setDangerRatio(5, i, pLoopCity.happyLevel(), pLoopCity.unhappyLevel(0))
				self.setDangerRatio(6, i, pLoopCity.goodHealth(), pLoopCity.badHealth(False))

				# Religionen vorhanden/erlaubt
				iAnz, iMax = PAE_City.getCityReligionCount(pLoopCity)
				if iAnz > iMax:
						iState = 2
				elif iAnz == 0:
						iState = 0
				else:
						iState = -1
				screen.setTableText("CityListBackground", 7, i, self.getDangerText(u"%d/%d" % (iAnz, iMax), iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# PAE 7.22: Staatsreligion in der Stadt: Symbol, sonst rot keine, ohne Staatsreligion grau
				iStateReligion = gc.getPlayer(iOwner).getStateReligion()
				if iStateReligion == -1:
						szText = self.getDangerText(u"-", 0)
				elif pLoopCity.isHasReligion(iStateReligion):
						szText = u"%c" % gc.getReligionInfo(iStateReligion).getChar()
				else:
						szText = self.getDangerText(localText.getText("TXT_KEY_NONE", ()), 2)
				screen.setTableText("CityListBackground", 8, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Fremdkultur in Prozent, PAE 7.24 ohne Barbarenkultur
				iValue = 100 - pLoopCity.plot().calculateCulturePercent(iOwner) - pLoopCity.plot().calculateCulturePercent(gc.getBARBARIAN_PLAYER())
				if iValue >= 50:
						iState = 2
				elif iValue >= 20:
						iState = 1
				elif iValue <= 0:
						iState = 0
				else:
						iState = -1
				screen.setTableInt("CityListBackground", 9, i, self.getDangerText(u"%d%%" % max(0, iValue), iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Auswanderung in Prozent
				szText, iValue = PAE_City.getEmigrationStatus(pLoopCity)
				if iValue > 5:
						iState = 2
				elif iValue > 0:
						iState = 1
				else:
						iState = 0
				screen.setTableInt("CityListBackground", 10, i, self.getDangerText(u"%d%%" % iValue, iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Brandgefahr als Stufe
				iLevel = PAE_City.getCityFireLevel(pLoopCity)
				iState = [0, -1, 1, 2, 2][iLevel]
				screen.setTableText("CityListBackground", 11, i, self.getDangerText(PAE_City.getCityFireLevelText(pLoopCity), iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				# Versorgung: Einheiten/versorgbar
				iMax, iUnits = PAE_City.getSupplyStatus(pLoopCity)
				if iUnits > iMax:
						iState = 2
				else:
						iState = -1
				screen.setTableText("CityListBackground", 12, i, self.getDangerText(u"%d/%d" % (iUnits, iMax), iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Hunger: Runden bis die Stadt schrumpft
				iDiff = pLoopCity.foodDifference(True)
				if iDiff < 0:
						iTurns = pLoopCity.getFood() / (-iDiff) + 1
						if iTurns <= 3:
								iState = 2
						else:
								iState = 1
						screen.setTableInt("CityListBackground", 13, i, self.getDangerText(u"%d" % iTurns, iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)
				else:
						screen.setTableText("CityListBackground", 13, i, self.getDangerText(u"-", 0), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# PAE 7.24 Gegenspionage: Zuschlag auf die Abfangchance, gruen bei eigenem Spion
				iValue = pLoopCity.getCounterSpyPercent()
				if pLoopCity.isCounterSpyOnGuard():
						iState = 3
				elif iValue == 0:
						iState = 0
				else:
						iState = -1
				screen.setTableInt("CityListBackground", 14, i, self.getDangerText(u"%d" % iValue, iState), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

				# Wachstum wie Seite 1
				screen.setTableText("CityListBackground", 15, i, self.getGrowthText(pLoopCity), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

		# Gut/Schlecht in eine Zelle
		def setDangerRatio(self, iCol, i, iGood, iBad):
				if iBad > iGood:
						iState = 2
				elif iBad >= iGood - 1:
						iState = 1
				else:
						iState = 3
				szText = self.getDangerText(u"%d/%d" % (iGood, iBad), iState)
				self.getScreen().setTableText("CityListBackground", iCol, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)


		# ################### PAGE 8 ###### Handwerk PAE 7.24 ##############

		# PAE 7.24 Vorteile eines Gebaeudes nur als Symbole, die Werte stehen im Mouseover des Gebaeude-Buttons
		# Rueckgabe: Symbol der Ressource oder leer, Liste der anderen Symbole
		def getBuildingBenefits(self, eBuilding):
				pInfo = gc.getBuildingInfo(eBuilding)
				szBonus = u""
				lSymbols = []
				iHappy = pInfo.getHappiness()
				iHealth = pInfo.getHealth()
				# Ressource, die das Gebaeude liefert, samt Zufriedenheit und Gesundheit daraus
				eBonus = pInfo.getFreeBonus()
				if eBonus != -1 and pInfo.getNumFreeBonuses() > 0:
						szBonus = u"%c" % gc.getBonusInfo(eBonus).getChar()
						iHappy += gc.getBonusInfo(eBonus).getHappiness()
						iHealth += gc.getBonusInfo(eBonus).getHealth()
				if iHappy > 0:
						lSymbols.append(u"%c" % CyGame().getSymbolID(FontSymbols.HAPPY_CHAR))
				elif iHappy < 0:
						lSymbols.append(u"%c" % CyGame().getSymbolID(FontSymbols.UNHAPPY_CHAR))
				if iHealth > 0:
						lSymbols.append(u"%c" % CyGame().getSymbolID(FontSymbols.HEALTHY_CHAR))
				elif iHealth < 0:
						lSymbols.append(u"%c" % CyGame().getSymbolID(FontSymbols.UNHEALTHY_CHAR))
				# Nahrung, Produktion, Handel: fest, in Prozent oder nur mit Ressource, z.B. Elfenbeinmarkt
				for i in range(YieldTypes.NUM_YIELD_TYPES):
						bYield = pInfo.getYieldChange(i) > 0 or pInfo.getYieldModifier(i) > 0
						if not bYield:
								for eLoopBonus in range(gc.getNumBonusInfos()):
										if pInfo.getBonusYieldModifier(eLoopBonus, i) > 0:
												bYield = True
												break
						if bYield:
								lSymbols.append(u"%c" % gc.getYieldInfo(i).getChar())
				# Gold, Forschung, Kultur, Spionage
				for i in range(CommerceTypes.NUM_COMMERCE_TYPES):
						if pInfo.getCommerceModifier(i) > 0:
								lSymbols.append(u"%c" % gc.getCommerceInfo(i).getChar())
				# Handelswege
				if pInfo.getTradeRoutes() > 0:
						lSymbols.append(u"%c" % CyGame().getSymbolID(FontSymbols.TRADE_CHAR))
				return szBonus, lSymbols

		# PAE 7.24 Spaltenkopf mit hoechstens 3 Symbolen, die Tabelle braucht etwas Rand
		# bei schmaler Spalte kleinere Schrift, danach ohne Ressource, dann weniger Symbole
		def getBenefitHeader(self, eBuilding, iWidth):
				szBonus, lSymbols = self.getBuildingBenefits(eBuilding)
				if szBonus:
						lSymbols = lSymbols[:2]
				else:
						lSymbols = lSymbols[:3]
				lTexts = [szBonus + u"".join(lSymbols)]
				for i in range(len(lSymbols), 0, -1):
						lTexts.append(u"".join(lSymbols[:i]))
				szText = u""
				for szSymbols in lTexts:
						for iFont in [2, 1]:
								szText = u"<font=%d>" % iFont + szSymbols + u"</font>"
								if CyInterface().determineWidth(szText) <= iWidth - 12:
										return szText
				return szText

		def drawHeaders8(self):
				screen = self.getScreen()
				player = gc.getPlayer(CyGame().getActivePlayer())
				W = self.nTableWidth
				N = self.nNormalizedTableWidth
				lLimit, lLocal = PAE_City.getAdvisorBonusBuildings(player)
				lBuildings = lLimit + lLocal

				ButtonSize = 46
				iFirst = (20 * W) / N + (120 * W) / N
				ColWidth = max((W - iFirst - 15) / max(1, len(lBuildings)), ButtonSize)

				screen.setTableColumnHeader("CityListBackground", 0, "", (20 * W) / N)
				screen.setTableColumnHeader("CityListBackground", 1, "<font=2>" + self.getNameHeader() + "</font>", (120 * W) / N)

				for n in range(len(lBuildings)):
						eBuilding = lBuildings[n]
						pInfo = gc.getBuildingInfo(eBuilding)
						screen.setImageButton(self.getNextWidgetName(), pInfo.getButton(), 78 + iFirst + ColWidth * n + (ColWidth - ButtonSize) / 2, 12, ButtonSize, ButtonSize, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BUILDING, eBuilding, -1)
						szText = u""
						if eBuilding in lLimit:
								# Reichslimit: gebaut und im Bau / maximal, gruen = noch baubar, rot = mehr als erlaubt
								iMax, lBonus = PAE_City.getBonusBuildingLimit(player, eBuilding)
								iAnz = player.getBuildingClassCountPlusMaking(pInfo.getBuildingClassType())
								if iAnz > iMax:
										iState = 2
								elif iAnz < iMax:
										iState = 3
								elif iMax == 0:
										iState = 0
								else:
										iState = -1
								szLimit = self.getDangerText(u"%d/%d" % (iAnz, iMax), iState)
								szText = u"<font=2>" + szLimit + u"</font>"
								# untere Zeile: Limit mit den Ressourcen, die es bestimmen
								szLine = pInfo.getDescription() + u" " + szLimit + u":"
								for eBonus, iNum in lBonus:
										szLine += u" %d%c" % (iNum, gc.getBonusInfo(eBonus).getChar())
								screen.setLabel(self.getNextWidgetName(), "Background", u"<font=2>" + szLine + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
										80 + n * W / len(lLimit), self.nScreenHeight - 100, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
						else:
								szText = self.getBenefitHeader(eBuilding, ColWidth)
						screen.setTableColumnHeader("CityListBackground", 2 + n, szText, ColWidth)

				screen.setLabel(self.getNextWidgetName(), "Background", u"<font=2>" + localText.getText("TXT_KEY_DOMESTIC_ADVISOR_LEGENDE_CRAFT", ()) + u"</font>", CvUtil.FONT_LEFT_JUSTIFY,
						80, self.nScreenHeight - 74, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

		def updateTable8(self, pLoopCity, i):
				screen = self.getScreen()
				iOwner = pLoopCity.getOwner()
				player = gc.getPlayer(iOwner)

				# City status (button), Name
				screen.setTableText("CityListBackground", 0, i, "", self.getButtonCityStatus(pLoopCity), WidgetTypes.WIDGET_ZOOM_CITY, iOwner, pLoopCity.getID(), CvUtil.FONT_LEFT_JUSTIFY)
				screen.setTableText("CityListBackground", 1, i, self.getCityName(pLoopCity), "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)

				lLimit, lLocal = PAE_City.getAdvisorBonusBuildings(player)
				lBuildings = lLimit + lLocal
				for n in range(len(lBuildings)):
						eBuilding = lBuildings[n]
						if pLoopCity.getNumRealBuilding(eBuilding):
								szText = u"1"
						elif pLoopCity.getFirstBuildingOrder(eBuilding) != -1:
								szText = u"%c" % gc.getYieldInfo(YieldTypes.YIELD_PRODUCTION).getChar()
						elif pLoopCity.canConstruct(eBuilding, False, False, False):
								szText = self.getDangerText(u"0", 3)
						else:
								if eBuilding in lLimit:
										iMax = PAE_City.getBonusBuildingLimit(player, eBuilding)[0]
										bPossible = player.getBuildingClassCountPlusMaking(gc.getBuildingInfo(eBuilding).getBuildingClassType()) < iMax
								else:
										bPossible = PAE_City.isBuildingBonusNearby(pLoopCity, eBuilding)
								if bPossible:
										szText = self.getDangerText(u"0", 2)
								else:
										szText = u""
						screen.setTableText("CityListBackground", 2 + n, i, szText, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_CENTER_JUSTIFY)

		# ################### END PAGES ###################################

		def getButtonCityStatus(self, pLoopCity):
				iBuildingSiedlung = gc.getInfoTypeForString("BUILDING_SIEDLUNG")
				iBuildingKolonie = gc.getInfoTypeForString("BUILDING_KOLONIE")
				iBuildingCity = gc.getInfoTypeForString("BUILDING_STADT")
				iBuildingProvinz = gc.getInfoTypeForString("BUILDING_PROVINZ")
				iBuildingMetropole = gc.getInfoTypeForString("BUILDING_METROPOLE")
				iCivilWar = gc.getInfoTypeForString("BUILDING_CIVIL_WAR")
				if pLoopCity.getNumRealBuilding(iBuildingMetropole):
						if pLoopCity.getOccupationTimer() or pLoopCity.getNumRealBuilding(iCivilWar):
							return "Art/Interface/Buttons/General/button_riot_city_stufe5.dds"
						else:
							return gc.getBuildingInfo(iBuildingMetropole).getButton()
				elif pLoopCity.getNumRealBuilding(iBuildingProvinz):
						if pLoopCity.getOccupationTimer() or pLoopCity.getNumRealBuilding(iCivilWar):
							return "Art/Interface/Buttons/General/button_riot_city_stufe4.dds"
						else:
							return gc.getBuildingInfo(iBuildingProvinz).getButton()
				elif pLoopCity.getNumRealBuilding(iBuildingCity):
						if pLoopCity.getOccupationTimer() or pLoopCity.getNumRealBuilding(iCivilWar):
							return "Art/Interface/Buttons/General/button_riot_city_stufe3.dds"
						else:
							return gc.getBuildingInfo(iBuildingCity).getButton()
				elif pLoopCity.getNumRealBuilding(iBuildingKolonie):
						if pLoopCity.getOccupationTimer() or pLoopCity.getNumRealBuilding(iCivilWar):
							return "Art/Interface/Buttons/General/button_riot_city_stufe2.dds"
						else:
							return gc.getBuildingInfo(iBuildingKolonie).getButton()
				else:
						if pLoopCity.getOccupationTimer() or pLoopCity.getNumRealBuilding(iCivilWar):
							return "Art/Interface/Buttons/General/button_riot_city_stufe1.dds"
						else:
							return gc.getBuildingInfo(iBuildingSiedlung).getButton()

		def getCityName(self, pLoopCity):
				# City name: font-color: white (normal), red (riot/civil war)
				if pLoopCity.getNumRealBuilding(gc.getInfoTypeForString("BUILDING_CIVIL_WAR")) or pLoopCity.getOccupationTimer():
						szName = localText.getText("TXT_KEY_COLOR_NEGATIVE", ()) + pLoopCity.getName() + localText.getText("TXT_KEY_COLOR_REVERT", ())
						szName += u"%c" % CyGame().getSymbolID(FontSymbols.OCCUPATION_CHAR)
				else:
						szName = pLoopCity.getName()

				# Symbol: Stern: Capital (gold) or provincial palace (silver)
				if pLoopCity.isCapital():
						szName += u"%c" % CyGame().getSymbolID(FontSymbols.STAR_CHAR)
				elif pLoopCity.isGovernmentCenter():
						szName += u"%c" % CyGame().getSymbolID(FontSymbols.SILVER_STAR_CHAR)

				# Symbol: Religion
				for iReligion in range(gc.getNumReligionInfos()):
						if pLoopCity.isHasReligion(iReligion):
								if pLoopCity.isHolyCityByType(iReligion):
										szName += u"%c" % gc.getReligionInfo(iReligion).getHolyCityChar()
								else:
										szName += u"%c" % gc.getReligionInfo(iReligion).getChar()

				# Symbol: Kult
				for iCorporation in range(gc.getNumCorporationInfos()):
						if pLoopCity.isHeadquartersByType(iCorporation):
								szName += u"%c" % gc.getCorporationInfo(iCorporation).getHeadquarterChar()
						elif pLoopCity.isActiveCorporation(iCorporation):
								szName += u"%c" % gc.getCorporationInfo(iCorporation).getChar()

				return szName

		# Draw the specialist and their increase and decrease buttons
		def drawSpecialists(self):
				screen = self.getScreen()

				for i in range(gc.getNumSpecialistInfos()):
						if (gc.getSpecialistInfo(i).isVisible()):
								szName = "SpecialistImage" + str(i)
								screen.setImageButton(szName, gc.getSpecialistInfo(i).getTexture(), self.nFirstSpecialistX + (self.nSpecialistDistance * i),
																			self.nSpecialistY, self.nSpecialistWidth, self.nSpecialistLength, WidgetTypes.WIDGET_CITIZEN, i, -1)
								screen.hide(szName)

								szName = "SpecialistPlus" + str(i)
								screen.setButtonGFC(szName, u"", "", self.nFirstSpecialistX + (self.nSpecialistDistance * i) + self.nPlusOffsetX, self.nSpecialistY + self.nPlusOffsetY,
																		self.nPlusWidth, self.nPlusHeight, WidgetTypes.WIDGET_CHANGE_SPECIALIST, i, 1, ButtonStyles.BUTTON_STYLE_CITY_PLUS)
								screen.hide(szName)

								szName = "SpecialistMinus" + str(i)
								screen.setButtonGFC(szName, u"", "", self.nFirstSpecialistX + (self.nSpecialistDistance * i) + self.nMinusOffsetX, self.nSpecialistY + self.nMinusOffsetY,
																		self.nMinusWidth, self.nMinusHeight, WidgetTypes.WIDGET_CHANGE_SPECIALIST, i, -1, ButtonStyles.BUTTON_STYLE_CITY_MINUS)
								screen.hide(szName)

								szName = "SpecialistText" + str(i)
								screen.setLabel(szName, "Background", "", CvUtil.FONT_LEFT_JUSTIFY, self.nFirstSpecialistX + (self.nSpecialistDistance * i) +
																self.nSpecTextOffsetX, self.nSpecialistY + self.nSpecTextOffsetY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
								screen.hide(szName)

		def hideSpecialists(self):
				screen = self.getScreen()
				for i in range(gc.getNumSpecialistInfos()):
						if (gc.getSpecialistInfo(i).isVisible()):
								screen.hide("SpecialistImage" + str(i))
								screen.hide("SpecialistPlus" + str(i))
								screen.hide("SpecialistMinus" + str(i))
								screen.hide("SpecialistText" + str(i))

		def updateSpecialists(self):
				""" Function which shows the specialists."""
				screen = self.getScreen()

				if (CyInterface().isOneCitySelected()):

						city = CyInterface().getHeadSelectedCity()
						nPopulation = city.getPopulation()
						nFreeSpecial = city.totalFreeSpecialists()

						for i in range(gc.getNumSpecialistInfos()):
								if (gc.getSpecialistInfo(i).isVisible()):
										szName = "SpecialistImage" + str(i)
										screen.show(szName)

										szName = "SpecialistText" + str(i)
										screen.setLabel(szName, "Background", str(city.getSpecialistCount(i)) + "/" + str(city.getMaxSpecialistCount(i)), CvUtil.FONT_LEFT_JUSTIFY, self.nFirstSpecialistX +
																		(self.nSpecialistDistance * i) + self.nSpecTextOffsetX, self.nSpecialistY + self.nSpecTextOffsetY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
										screen.show(szName)

										# If the specialist is valid and we can increase it
										szName = "SpecialistPlus" + str(i)
										if (city.isSpecialistValid(i, 1) and (city.getForceSpecialistCount(i) < (nPopulation + nFreeSpecial))):
												screen.show(szName)
										else:
												screen.hide(szName)

										# if we HAVE specialists already and they're not forced.
										szName = "SpecialistMinus" + str(i)
										if (city.getSpecialistCount(i) > 0 or city.getForceSpecialistCount(i) > 0):
												screen.show(szName)
										else:
												screen.hide(szName)
				else:
						self.hideSpecialists()

		# Will handle the input for this screen...
		def handleInput(self, inputClass):
				' Calls function mapped in DomesticAdvisorInputMap'
				# only get from the map if it has the key

				if (inputClass.getNotifyCode() == NotifyCode.NOTIFY_LISTBOX_ITEM_SELECTED):
						if (inputClass.getMouseX() == 0):
								screen = self.getScreen()
								screen.hideScreen()

								CyInterface().selectCity(gc.getPlayer(inputClass.getData1()).getCity(inputClass.getData2()), True)

								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
								popupInfo.setText(u"showDomesticAdvisor")
								popupInfo.addPopup(inputClass.getData1())
						else:
								
								if (self.iActiveTab == 1 or self.iActiveTab == 4):
										# BTS standard
										self.updateAppropriateCitySelection()
										self.updateSpecialists()
								else:
										# PAE: got to city on map
										screen = self.getScreen()
										screen.hideScreen()
										self.updateAppropriateCitySelection()
										CyCamera().JustLookAtPlot(CyInterface().getHeadSelectedCity().plot())


				elif (inputClass.getNotifyCode() == NotifyCode.NOTIFY_CLICKED):

						szWidgetName = inputClass.getFunctionName() + str(inputClass.getID())

						if (inputClass.getFunctionName() == "DomesticSplit"):
								screen = self.getScreen()
								screen.hideScreen()
						elif self.getTabFromWidget(szWidgetName) > 0:
								self.iActiveTab = self.getTabFromWidget(szWidgetName)
								self.interfaceScreen()
						elif inputClass.getButtonType() == WidgetTypes.WIDGET_GENERAL:
								if inputClass.getData1() == 764:
										CyMessageControl().sendModNetMessage(764, CyGame().getActivePlayer(), -1, -1, -1)
										self.getScreen().hideScreen()
								elif inputClass.getData1() == 709:
										CyMessageControl().sendModNetMessage(709, -1, -1, -1, CyGame().getActivePlayer())
										self.getScreen().hideScreen()
								elif inputClass.getData1() == 1 and inputClass.getData2() != -1:
										pPlayer = gc.getPlayer(CyGame().getActivePlayer())
										pUnit = pPlayer.getUnit(inputClass.getData2())
										CyCamera().JustLookAtPlot(pUnit.plot())
										CyInterface().selectUnit(pUnit, True, True, True)
										self.getScreen().hideScreen()
						 
						#PB Mod - Remove Pause
						if inputClass.getData1() == 301311:
							if gc.getGame().isPaused() and not CyGame().isPitbossHost():
								# Cause crash on PB server is host os is Linux
								#gc.sendPause(-1)
								# Workaround.
								gc.sendChat("RemovePause", ChatTargetTypes.CHATTARGET_ALL)
								screen = CyGInterfaceScreen( "DomesticAdvisor", CvScreenEnums.DOMESTIC_ADVISOR )
								screen.hideScreen()

				return 0

		# PAE 7.21: Nummer des angeklickten Reiters, 0 wenn kein Reiter
		def getTabFromWidget(self, szWidgetName):
				for szTabA, szTabB, iTab in self.lTabWidgets:
						if szWidgetName in (szTabA, szTabB):
								return iTab
				return 0

		def updateAppropriateCitySelection(self):
				nCities = gc.getPlayer(gc.getGame().getActivePlayer()).getNumCities()
				screen = self.getScreen()
				screen.updateAppropriateCitySelection("CityListBackground", nCities, 1)
				self.listSelectedCities = []
				for i in range(nCities):
						if screen.isRowSelected("CityListBackground", i):
								self.listSelectedCities.append(screen.getTableText("CityListBackground", 2, i))

		def update(self, fDelta):
				if (CyInterface().isDirty(InterfaceDirtyBits.Domestic_Advisor_DIRTY_BIT) == True):
						CyInterface().setDirty(InterfaceDirtyBits.Domestic_Advisor_DIRTY_BIT, False)

						player = gc.getPlayer(CyGame().getActivePlayer())

						i = 0
						(loopCity, iter) = player.firstCity(False)
						while loopCity:
								# if not loopCity.isNone() and loopCity.getOwner() == player.getID(): #only valid cities
								# PAE 7.21: Seite 7 fehlte, sonst ueberschreibt Seite 1 die Zellen
								if (self.iActiveTab == 8):
										self.updateTable8(loopCity, i)
								elif (self.iActiveTab == 7):
										self.updateTable7(loopCity, i)
								elif (self.iActiveTab == 6):
										self.updateTable6(loopCity, i)
								elif (self.iActiveTab == 5):
										self.updateTable5(loopCity, i)
								elif (self.iActiveTab == 4):
										self.updateTable4(loopCity, i)
								elif (self.iActiveTab == 3):
										self.updateTable3(loopCity, i)
								elif (self.iActiveTab == 2):
										self.updateTable2(loopCity, i)
								else:
										self.updateTable(loopCity, i)
								i += 1
								(loopCity, iter) = player.nextCity(iter, False)

						self.updateSpecialists()

		def getScreen(self):
				return CyGInterfaceScreen("DomesticAdvisor", CvScreenEnums.DOMESTIC_ADVISOR)

		def getNextWidgetName(self):
				szName = self.WIDGET_ID + str(self.nWidgetCount)
				self.nWidgetCount += 1
				return szName

		def deleteAllWidgets(self, iNumPermanentWidgets=0):
				screen = self.getScreen()
				i = self.nWidgetCount - 1
				while (i >= iNumPermanentWidgets):
						self.nWidgetCount = i
						screen.deleteWidget(self.getNextWidgetName())
						i -= 1
				self.nWidgetCount = iNumPermanentWidgets

				return
