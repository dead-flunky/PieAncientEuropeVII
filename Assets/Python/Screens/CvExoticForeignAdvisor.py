# Sid Meier's Civilization 4
# Copyright Firaxis Games 2005

# Thanks to Requies and Elhoim from CivFanatics for this interface mod

from CvPythonExtensions import (CyGlobalContext, CyArtFileMgr, CyTranslator,
																FontTypes, NotifyCode, WidgetTypes, PanelStyles,
																CyGameTextMgr, InputTypes, YieldTypes,
																TradeData, TradeableItems, PopupStates,
																CyGame, CommerceTypes, MouseFlags, TableStyles,
																ButtonStyles, GenericButtonSizes, DenialTypes,
																GameOptionTypes, InterfaceDirtyBits, CyInterface, ActivationTypes)
import CvUtil
# import ScreenInput
# import CvScreenEnums
# import math

############################################
### BEGIN CHANGES ENHANCED INTERFACE MOD ###
############################################
import IconGrid
#from IconGrid import IconGrid
##########################################
### END CHANGES ENHANCED INTERFACE MOD ###
##########################################

import CvForeignAdvisor
import DomPyHelpers
import TechTree
import re

# globals
gc = CyGlobalContext()
ArtFileMgr = CyArtFileMgr()
localText = CyTranslator()

PyPlayer = DomPyHelpers.DomPyPlayer
PyCity = DomPyHelpers.DomPyCity

# Debugging help
def ExoticForPrint(stuff):
		stuff = "ExoForAdv: " + stuff
		CvUtil.pyPrint(stuff)

# this class is shared by both the resource and technology foreign advisors
class CvExoticForeignAdvisor (CvForeignAdvisor.CvForeignAdvisor):
		"Exotic Foreign Advisor Screen"

		def __init__(self):
				CvForeignAdvisor.CvForeignAdvisor.__init__(self)

#   help (CyPlayer)
#   help (CyGInterfaceScreen)
				self.GLANCE_HEADER = "ForeignAdvisorGlanceHeader"
				self.GLANCE_BUTTON = "ForeignAdvisorPlusMinus"
				self.X_LINK = 0
				self.Y_LINK = 726

				self.X_GLANCE_OFFSET = 10
				self.Y_GLANCE_OFFSET = 2
				self.GLANCE_BUTTON_SIZE = 30
				self.PLUS_MINUS_SIZE = 30
				self.bGlancePlus = True

############################################
### BEGIN CHANGES ENHANCED INTERFACE MOD ###
############################################

				###################
				# General options #
				###################

				# Show the names of the leaders if 'True'
				self.SHOW_LEADER_NAMES = False

				# Show a border around the rows
				self.SHOW_ROW_BORDERS = True

				# Minimum space at the top and bottom of the screen.
				self.MIN_TOP_BOTTOM_SPACE = 60

				# Minimum space at the left and right end of the screen.
				self.MIN_LEFT_RIGHT_SPACE = 25

				# Extra border at the left and right ends of the column groups (import/export)
				self.GROUP_BORDER = 8

				# Extra space before the label of the column groups (import/export)
				self.GROUP_LABEL_OFFSET = "   "

				# Minimum space between the columns
				self.MIN_COLUMN_SPACE = 5

				# Minimum space between the rows
				self.MIN_ROW_SPACE = 1

				##########################
				# Resources view options #
				##########################

				# If 'True', the amount for each surplus resource is subtracted by one. So it shows how many you
				# can give away without losing the resource yourself. This value isn't affected by any default
				# layout.
				self.RES_SHOW_EXTRA_AMOUNT = True

				# If 'True', the amount's are shown as an overlay on top of the lower left corner of the resources.
				# If 'False', the amount's are shown below the resources so you'll need to use a higher value for
				# self.RES_SURPLUS_HEIGHT (see below).
				self.RES_SHOW_SURPLUS_AMOUNT_ON_TOP = True

				# If 'True', the resource columns are grouped as import and export.
				self.RES_SHOW_IMPORT_EXPORT_HEADER = True

				# If 'True', two extra columns are used to display resources that are traded in active deals.
				self.RES_SHOW_ACTIVE_TRADE = True

				# Height of the panel showing the surplus resources. If self.RES_SHOW_SURPLUS_AMOUNT_ON_TOP is 'False'
				# you'll need to set a higher value for this variable (110 is recommended).
				self.RES_SURPLUS_HEIGHT = 80

				self.RES_GOLD_COL_WIDTH = 25

				# Space between the two panels.
				self.RES_PANEL_SPACE = 0

				#############################
				# Technologies view options #
				#############################

				# If 'True', use icon size 32x32
				# If 'False', use icon size 64x64
				self.TECH_USE_SMALL_ICONS = True

				self.TECH_GOLD_COL_WITH = 60

				###############
				# End options #
				###############

				self.TITLE_HEIGHT = 24
				self.TABLE_CONTROL_HEIGHT = 24
				self.RESOURCE_ICON_SIZE = 34
				self.SCROLL_TABLE_UP = 1
				self.SCROLL_TABLE_DOWN = 2

##########################################
### END CHANGES ENHANCED INTERFACE MOD ###
##########################################

				self.SCREEN_DICT = {
						"BONUS": 0,
						"TECH": 1,
						"RELATIONS": 2,
						"ACTIVE_TRADE": 3,
						"INFO": 4,
						"GLANCE": 5,
						"WAR": 6,  # PAE 7.24
				}

				self.REV_SCREEN_DICT = {}

				for key, value in self.SCREEN_DICT.items():
						self.REV_SCREEN_DICT[value] = key

				self.DRAW_DICT = {
						"BONUS": self.drawResourceDeals,
						"TECH": self.drawTechDeals,
						"RELATIONS": self.drawRelations,
						"ACTIVE_TRADE": self.drawActive,
						"INFO": self.drawInfo,
						"GLANCE": self.drawGlance,
						"WAR": self.drawWarDeals,
				}

				self.TXT_KEY_DICT = {
						"BONUS": "TXT_KEY_FOREIGN_ADVISOR_RESOURCES",
						"TECH": "TXT_KEY_FOREIGN_ADVISOR_TECHS",
						"RELATIONS": "TXT_KEY_FOREIGN_ADVISOR_RELATIONS",
						"ACTIVE_TRADE": "TXT_KEY_FOREIGN_ADVISOR_ACTIVE",
						"INFO": "TXT_KEY_FOREIGN_ADVISOR_INFO",
						"GLANCE": "TXT_KEY_FOREIGN_ADVISOR_GLANCE",
						"WAR": "TXT_KEY_CONCEPT_WAR",
				}

				self.ORDER_LIST = ["RELATIONS",
													 "GLANCE",
													 "ACTIVE_TRADE",
													 "BONUS",
													 "INFO",
													 "TECH",
													 "WAR"]

				self.iDefaultScreen = self.SCREEN_DICT["RELATIONS"]

		def interfaceScreen(self, iScreen):

				self.ATTITUDE_DICT = {
						"COLOR_GREEN": re.sub(":", "|", localText.getText("TXT_KEY_ATTITUDE_FRIENDLY", ())),
						"COLOR_CYAN": re.sub(":", "|", localText.getText("TXT_KEY_ATTITUDE_PLEASED", ())),
						"COLOR_MAGENTA": re.sub(":", "|", localText.getText("TXT_KEY_ATTITUDE_ANNOYED", ())),
						"COLOR_RED": re.sub(":", "|", localText.getText("TXT_KEY_ATTITUDE_FURIOUS", ())),
				}

				self.objTechTree = TechTree.TechTree()

				if (iScreen < 0):
						if (self.iScreen < 0):
								iScreen = self.iDefaultScreen
						else:
								iScreen = self.iScreen

				self.EXIT_TEXT = u"<font=4>" + localText.getText("TXT_KEY_PEDIA_SCREEN_EXIT", ()).upper() + u"</font>"
				self.SCREEN_TITLE = u"<font=4b>" + localText.getText("TXT_KEY_FOREIGN_ADVISOR_TITLE", ()).upper() + u"</font>"

				if (self.iScreen != iScreen):
						self.killScreen()
						self.iScreen = iScreen

				screen = self.getScreen()
				if screen.isActive():
						return
				screen.setRenderInterfaceOnly(True)
				screen.showScreen(PopupStates.POPUPSTATE_IMMEDIATE, False)

				self.iActiveLeader = CyGame().getActivePlayer()
				#self.iSelectedLeader = self.iActiveLeader
				#self.listSelectedLeaders = []
				# self.listSelectedLeaders.append(self.iSelectedLeader)

############################################
### BEGIN CHANGES ENHANCED INTERFACE MOD ###
############################################
				#self.W_SCREEN = screen.getXResolution()
				#self.H_SCREEN = screen.getYResolution()
				self.X_EXIT = self.W_SCREEN - 10
				self.W_LINKS = self.W_SCREEN - 144

				self.Y_EXIT = self.H_SCREEN - 42
				self.Y_LINK = self.H_SCREEN - 42
				self.Y_BOTTOM_PANEL = self.H_SCREEN - 55

				# Set the background and exit button, and show the screen
				screen.setDimensions(0, 0, self.W_SCREEN, self.H_SCREEN)
				screen.addDrawControl(self.BACKGROUND_ID, ArtFileMgr.getInterfaceArtInfo("SCREEN_BG_OPAQUE").getPath(), 0, 0, self.W_SCREEN, self.H_SCREEN, WidgetTypes.WIDGET_GENERAL, -1, -1)
				screen.addPanel("TopPanel", u"", u"", True, False, 0, 0, self.W_SCREEN, 55, PanelStyles.PANEL_STYLE_TOPBAR)
				screen.addPanel("BottomPanel", u"", u"", True, False, 0, self.Y_BOTTOM_PANEL, self.W_SCREEN, 55, PanelStyles.PANEL_STYLE_BOTTOMBAR)
##########################################
### END CHANGES ENHANCED INTERFACE MOD ###
##########################################

				# Set the background and exit button, and show the screen
				screen.setDimensions(screen.centerX(0), screen.centerY(0), self.W_SCREEN, self.H_SCREEN)
				screen.showWindowBackground(False)
				screen.setText(self.EXIT_ID, "", self.EXIT_TEXT, CvUtil.FONT_RIGHT_JUSTIFY, self.X_EXIT, self.Y_EXIT, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_CLOSE_SCREEN, -1, -1)

				self.nWidgetCount = 0
				self.nLineCount = 0

				if (CyGame().isDebugMode()):
						self.szDropdownName = self.getWidgetName(self.DEBUG_DROPDOWN_ID)
						screen.addDropDownBoxGFC(self.szDropdownName, 22, 12, 300, WidgetTypes.WIDGET_GENERAL, -1, -1, FontTypes.GAME_FONT)
						for j in range(gc.getMAX_PLAYERS()):
								if (gc.getPlayer(j).isAlive()):
										screen.addPullDownString(self.szDropdownName, gc.getPlayer(j).getName(), j, j, False)

				CyInterface().setDirty(InterfaceDirtyBits.Foreign_Screen_DIRTY_BIT, False)

				# Draw leader heads
				self.drawContents(True)

		# Drawing Leaderheads
		def drawContents(self, bInitial):

				if (self.iScreen < 0):
						return

				self.deleteAllWidgets()

				screen = self.getScreen()

				# Header...
				screen.setLabel(self.getNextWidgetName(), "", self.SCREEN_TITLE, CvUtil.FONT_CENTER_JUSTIFY, self.W_SCREEN / 2, self.Y_TITLE, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

				if (self.REV_SCREEN_DICT.has_key(self.iScreen)):
						self.DRAW_DICT[self.REV_SCREEN_DICT[self.iScreen]](bInitial)
				else:
						return

				# Link to other Foreign advisor screens
				# PAE 7.24 kleinere Titel, Platz je nach Textbreite bis vor Beenden
				lTitles = []
				lWidths = []
				for szScreen in self.ORDER_LIST:
						szText = localText.getText(self.TXT_KEY_DICT[szScreen], ()).upper()
						lTitles.append(szText)
						lWidths.append(max(1, CyInterface().determineWidth(szText)))
				iGap = max(1, sum(lWidths) / (2 * len(lWidths)))
				iTotal = sum(lWidths) + iGap * len(lWidths)
				iUsed = 0

				for i in range(len(self.ORDER_LIST)):
						szTextId = self.getNextWidgetName()
						szScreen = self.ORDER_LIST[i]
						iSlot = lWidths[i] + iGap
						xLink = 5 + self.W_LINKS * (2 * iUsed + iSlot) / (2 * iTotal)
						iUsed += iSlot
						szText = lTitles[i]
						iData = self.SCREEN_DICT[szScreen]
						if self.iScreen == iData:
								szText = localText.getColorText(self.TXT_KEY_DICT[szScreen], (), gc.getInfoTypeForString("COLOR_YELLOW")).upper()
								iData = -1
						screen.setText(szTextId, "", u"<font=3>" + szText + u"</font>", CvUtil.FONT_CENTER_JUSTIFY, xLink, self.Y_LINK + 3, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_FOREIGN_ADVISOR, iData, -1)

		def drawActive(self, bInitial):
				CvForeignAdvisor.CvForeignAdvisor.drawActive(self)

		def drawInfo(self, bInitial):
				#   ExoticForPrint ("Entered drawInfo")

				screen = self.getScreen()

				# PAE 7.24 Zeilen mit festen Plaetzen, bevorzugte Staatsformen in eigenem Feld rechts
				mainPanelName = self.getNextWidgetName()
				screen.addScrollPanel(mainPanelName, u"", 10, 62, 1004, 628, PanelStyles.PANEL_STYLE_EXTERNAL)
				screen.setActivation(mainPanelName, ActivationTypes.ACTIVATE_NORMAL)

				iNumOptions = gc.getNumCivicOptionInfos()
				bShowFavorite = not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_RANDOM_PERSONALITIES)
				iActiveTeam = gc.getPlayer(self.iActiveLeader).getTeam()
				iFavX = 765
				iFavW = 220
				iMainW = 745
				iIconX = 290
				iIconDX = min(64, (iMainW - iIconX) / max(1, iNumOptions))
				iY = 0

				for iLoopPlayer in range(gc.getMAX_PLAYERS()):
						# PB Mod
						if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
								continue

						pLoopPlayer = gc.getPlayer(iLoopPlayer)
						if not pLoopPlayer.isAlive() or iLoopPlayer == self.iActiveLeader or pLoopPlayer.isBarbarian() or pLoopPlayer.isMinorCiv():
								continue
						if not gc.getTeam(pLoopPlayer.getTeam()).isHasMet(iActiveTeam) and not gc.getGame().isDebugMode():
								continue

						objLeaderHead = gc.getLeaderHeadInfo(pLoopPlayer.getLeaderType())

						# Name und Feld
						screen.setLabelAt(self.getNextWidgetName(), mainPanelName, u"<font=3>" + pLoopPlayer.getName() + u"</font>", CvUtil.FONT_LEFT_JUSTIFY, 12, iY + 2, 0.0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
						screen.attachPanelAt(mainPanelName, self.getNextWidgetName(), u"", u"", True, False, PanelStyles.PANEL_STYLE_MAIN_BLACK25, 10, iY + 22, iMainW, 66, WidgetTypes.WIDGET_GENERAL, -1, -1)
						screen.setImageButtonAt(self.getNextWidgetName(), mainPanelName, objLeaderHead.getButton(), 20, iY + 32, 46, 46, WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer, -1)

						# Religion
						nPlayerReligion = pLoopPlayer.getStateReligion()
						if nPlayerReligion != -1:
								objReligion = gc.getReligionInfo(nPlayerReligion)
								if pLoopPlayer.hasHolyCity(nPlayerReligion):
										szPlayerReligion = u"%c" % objReligion.getHolyCityChar()
								else:
										szPlayerReligion = u"%c" % objReligion.getChar()
								screen.setLabelAt(self.getNextWidgetName(), mainPanelName, u"<font=3>" + szPlayerReligion + u"</font>", CvUtil.FONT_CENTER_JUSTIFY, 95, iY + 46, 0.0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

						# Handel
						szText = localText.getText("TXT_KEY_FOREIGN_ADVISOR_TRADE", (self.calculateTrade(self.iActiveLeader, iLoopPlayer), ))
						screen.setLabelAt(self.getNextWidgetName(), mainPanelName, u"<font=3>" + szText + u"</font>", CvUtil.FONT_LEFT_JUSTIFY, 120, iY + 46, 0.0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

						# Staatsformen
						szText = localText.getText("TXT_KEY_CIVICS_SCREEN_TITLE", ()) + u":"
						screen.setLabelAt(self.getNextWidgetName(), mainPanelName, u"<font=3>" + szText + u"</font>", CvUtil.FONT_RIGHT_JUSTIFY, iIconX - 10, iY + 46, 0.0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
						for nCivicOption in range(iNumOptions):
								nCivic = pLoopPlayer.getCivics(nCivicOption)
								screen.setImageButtonAt(self.getNextWidgetName(), mainPanelName, gc.getCivicInfo(nCivic).getButton(), iIconX + nCivicOption * iIconDX, iY + 32, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_CIVIC, nCivic, 1)

						# Titel oben, Symbole mittig darunter
						iNumFavorites = objLeaderHead.getNumFavoriteCivics()
						if iNumFavorites > 0 and bShowFavorite:
								iCenter = iFavX + iFavW / 2
								szText = localText.getText("TXT_KEY_PEDIA_FAV_CIVIC", ())
								screen.setLabelAt(self.getNextWidgetName(), mainPanelName, u"<font=3>" + szText + u"</font>", CvUtil.FONT_CENTER_JUSTIFY, iCenter, iY + 2, 0.0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
								screen.attachPanelAt(mainPanelName, self.getNextWidgetName(), u"", u"", True, False, PanelStyles.PANEL_STYLE_MAIN_BLACK25, iFavX, iY + 22, iFavW, 66, WidgetTypes.WIDGET_GENERAL, -1, -1)
								iX = iCenter - (iNumFavorites * 64 - 18) / 2
								for i in range(iNumFavorites):
										nFavoriteCivic = objLeaderHead.getFavoriteCivics(i)
										screen.setImageButtonAt(self.getNextWidgetName(), mainPanelName, gc.getCivicInfo(nFavoriteCivic).getButton(), iX + i * 64, iY + 32, 46, 46, WidgetTypes.WIDGET_PEDIA_JUMP_TO_CIVIC, nFavoriteCivic, 1)

						iY += 96

		def calculateTrade(self, nPlayer, nTradePartner):
				# Trade status...
				nTotalTradeProfit = 0

				iPlayer = PyPlayer(nPlayer)

				# Loop through the cities
				cityList = iPlayer.getCityList()
				for pyLoopCity in cityList:
						pLoopCity = pyLoopCity.GetCy()
						# For each trade route possible
						for nTradeRoute in range(gc.getDefineINT("MAX_TRADE_ROUTES")):
								# Get the next trade city
								pTradeCity = pLoopCity.getTradeCity(nTradeRoute)
								# Not quite sure what this does but it's in the MainInterface
								# and I pretty much C&Ped :p
								if (pTradeCity and pTradeCity.getOwner() >= 0):
										for j in range(YieldTypes.NUM_YIELD_TYPES):
												nTradeProfit = pLoopCity.calculateTradeYield(j, pLoopCity.calculateTradeProfit(pTradeCity))
												# If the TradeProfit is greater than 0 add it to the total
												if (nTradeProfit > 0 and pTradeCity.getOwner() == nTradePartner):
														nTotalTradeProfit += nTradeProfit

				return nTotalTradeProfit

		def drawGlance(self, bInitial):
				#   ExoticForPrint ("Entered drawGlance")

				screen = self.getScreen()

				# Get the Players
				# playerActive = gc.getPlayer(self.iActiveLeader)

				# Put everything inside a main panel, so we get vertical scrolling
				mainPanelName = self.getNextWidgetName()
				screen.addPanel(mainPanelName, "", "", True, True, 0, 50, self.W_SCREEN, self.H_SCREEN - 100, PanelStyles.PANEL_STYLE_EMPTY)

				screen.attachPanel(mainPanelName, self.GLANCE_HEADER, "", "", False, True, PanelStyles.PANEL_STYLE_MAIN_BLACK50)

				# loop through all players and display leaderheads
				# Their leaderheads
				if (bInitial):
						self.nCount = 0
						self.ltPlayerRelations = [[0] * gc.getMAX_PLAYERS() for i in range(gc.getMAX_PLAYERS())]
						self.ltPlayerMet = [False] * gc.getMAX_PLAYERS()

						for iLoopPlayer in range(gc.getMAX_PLAYERS()):
								if (gc.getPlayer(iLoopPlayer).isAlive() and (gc.getTeam(gc.getPlayer(iLoopPlayer).getTeam()).isHasMet(gc.getPlayer(self.iActiveLeader).getTeam()) or gc.getGame().isDebugMode()) and not gc.getPlayer(iLoopPlayer).isBarbarian() and not gc.getPlayer(iLoopPlayer).isMinorCiv()):

										#         ExoticForPrint ("Player = %d" % iLoopPlayer)
										self.ltPlayerMet[iLoopPlayer] = True

										for nHost in range(gc.getMAX_PLAYERS()):
												if (gc.getPlayer(nHost).isAlive() and nHost != self.iActiveLeader and (gc.getTeam(gc.getPlayer(nHost).getTeam()).isHasMet(gc.getPlayer(self.iActiveLeader).getTeam()) or gc.getGame().isDebugMode()) and not gc.getPlayer(nHost).isBarbarian() and not gc.getPlayer(nHost).isMinorCiv()):
														nRelation = self.calculateRelations(nHost, iLoopPlayer)
														self.ltPlayerRelations[iLoopPlayer][nHost] = nRelation

										# Player panel
										self.nCount += 1

						self.nSpread = self.W_SCREEN / self.nCount

						if self.bReduceOnSelectedLeaders:
								if len(self.listSelectedLeaders) == 0:
										self.listSelectedLeaders.append(self.iActiveLeader)
								self.nSpread = self.W_SCREEN / (len(self.listSelectedLeaders))


#   ExoticForPrint ("# players = %d" % self.nCount)
#   fixed by Xist
				nCount = 0
				for iLoopPlayer in range(gc.getMAX_PLAYERS()):
						if self.ltPlayerMet[iLoopPlayer]:
								if (iLoopPlayer != self.iActiveLeader):  # TODO: Bug, this selection is not right
										# PB Mod
										if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
												continue
										szName = self.getNextWidgetName()
										screen.addCheckBoxGFCAt(self.GLANCE_HEADER, szName, gc.getLeaderHeadInfo(gc.getPlayer(iLoopPlayer).getLeaderType()).getButton(), ArtFileMgr.getInterfaceArtInfo("BUTTON_HILITE_SQUARE").getPath(
										), self.X_GLANCE_OFFSET + (self.nSpread * nCount), self.Y_GLANCE_OFFSET, self.GLANCE_BUTTON_SIZE, self.GLANCE_BUTTON_SIZE, WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer, self.iActiveLeader, ButtonStyles.BUTTON_STYLE_LABEL, False)
										if (self.iSelectedLeader == iLoopPlayer):
												screen.setState(szName, True)
										else:
												screen.setState(szName, False)

								else:
										if (self.bGlancePlus):
												nButtonStyle = ButtonStyles.BUTTON_STYLE_CITY_PLUS
										else:
												nButtonStyle = ButtonStyles.BUTTON_STYLE_CITY_MINUS

										screen.attachLabel(self.GLANCE_HEADER, "", "   ")
										screen.addCheckBoxGFCAt(self.GLANCE_HEADER, self.GLANCE_BUTTON, "", "", self.X_GLANCE_OFFSET + 8, self.Y_GLANCE_OFFSET, self.PLUS_MINUS_SIZE, self.PLUS_MINUS_SIZE, WidgetTypes.WIDGET_GENERAL, -1, -1, nButtonStyle, False)
										#screen.attachCheckBoxGFC(self.GLANCE_HEADER, self.GLANCE_BUTTON, "", "", self.PLUS_MINUS_SIZE, self.PLUS_MINUS_SIZE, WidgetTypes.WIDGET_GENERAL, -1, -1, nButtonStyle)

								nCount += 1

				self.drawGlanceRows(screen, mainPanelName, self.iSelectedLeader != self.iActiveLeader, self.iSelectedLeader)

		def calculateRelations(self, nPlayer, nTarget):
				if (nPlayer != nTarget and gc.getTeam(gc.getPlayer(nPlayer).getTeam()).isHasMet(gc.getPlayer(nTarget).getTeam())):
						nAttitude = 0
						szAttitude = CyGameTextMgr().getAttitudeString(nPlayer, nTarget)
#     ExoticForPrint (("%d toward %d" % (nPlayer, nTarget)) + str(szAttitude))
						ltPlusAndMinuses = re.findall("[-+][0-9]+\s?: ", szAttitude)
#     ExoticForPrint ("Length: %d" % len (ltPlusAndMinuses))
						for i in range(len(ltPlusAndMinuses)):
								nAttitude += int(ltPlusAndMinuses[i][:-2])
#     ExoticForPrint ("Attitude: %d" % nAttitude)
				else:
						return None
				return nAttitude

		def drawGlanceRows(self, screen, mainPanelName, bSorted=False, nPlayer=1):

				ltSortedRelations = [(None, -1)] * gc.getMAX_PLAYERS()
#   ExoticForPrint ("MAX Players = %d" % gc.getMAX_PLAYERS())
				if bSorted:
						self.loadColIntoList(self.ltPlayerRelations, ltSortedRelations, nPlayer)
						ltSortedRelations.sort()
						if (self.bGlancePlus):
								ltSortedRelations.reverse()
				else:
						self.loadColIntoList(self.ltPlayerRelations, ltSortedRelations, nPlayer)

				# loop through all players and display leaderheads
				for nOffset in range(gc.getMAX_PLAYERS()):
						if ltSortedRelations[nOffset][1] != -1:
								break

				for i in range(self.nCount):
						iLoopPlayer = ltSortedRelations[nOffset + i][1]
						# PB Mod
						if (iLoopPlayer != self.iActiveLeader and self.bReduceOnSelectedLeaders and
										not iLoopPlayer in self.listSelectedLeaders):
								continue

#     ExoticForPrint ("iLoopPlayer = %d" % iLoopPlayer)

						playerPanelName = self.getNextWidgetName()
						screen.attachPanel(mainPanelName, playerPanelName, "", "", False, True, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

						szName = self.getNextWidgetName()
						screen.attachCheckBoxGFC(playerPanelName, szName, gc.getLeaderHeadInfo(gc.getPlayer(iLoopPlayer).getLeaderType()).getButton(), ArtFileMgr.getInterfaceArtInfo(
								"BUTTON_HILITE_SQUARE").getPath(), self.GLANCE_BUTTON_SIZE, self.GLANCE_BUTTON_SIZE, WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer, self.iActiveLeader, ButtonStyles.BUTTON_STYLE_LABEL)

						nCount = 0
						for j in range(gc.getMAX_PLAYERS()):
								if self.ltPlayerMet[j]:
										if j != self.iActiveLeader:  # TODO: Wrong selection, too.
												# PB Mod
												# if j != CyGame().getActivePlayer() and (self.bReduceOnSelectedLeaders and not j in self.listSelectedLeaders):
												if (j != self.iActiveLeader and self.bReduceOnSelectedLeaders and
																not j in self.listSelectedLeaders):
														continue

												szName = self.getNextWidgetName()
												nAttitude = self.ltPlayerRelations[iLoopPlayer][j]
												if nAttitude is not None:
														szText = self.getAttitudeText(nAttitude, j, iLoopPlayer)
														screen.setTextAt(szName, playerPanelName, szText, CvUtil.FONT_CENTER_JUSTIFY, self.X_GLANCE_OFFSET + (self.nSpread * nCount),
																						 self.Y_GLANCE_OFFSET + (self.GLANCE_BUTTON_SIZE / 4), -0.1, FontTypes.GAME_FONT, WidgetTypes.WIDGET_LEADERHEAD, j, iLoopPlayer)
												else:
														szText = localText.getText("TXT_KEY_FOREIGN_ADVISOR_NONE", ())
														screen.setTextAt(szName, playerPanelName, szText, CvUtil.FONT_CENTER_JUSTIFY, self.X_GLANCE_OFFSET + (self.nSpread * nCount),
																						 self.Y_GLANCE_OFFSET + (self.GLANCE_BUTTON_SIZE / 4), -0.1, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
										nCount += 1

		def loadColIntoList(self, ltPlayers, ltTarget, nCol):
				nCount = 0
				for i in range(len(ltTarget)):
						if (self.ltPlayerMet[i]):
								# ExoticForPrint ("player met = %d; nCount = %d" % (i, nCount))
								ltTarget[nCount] = (ltPlayers[i][nCol], i)
								nCount += 1

		def getAttitudeText(self, nAttitude, nPlayer, nTarget):
				szText = str(nAttitude)
				szAttitude = CyGameTextMgr().getAttitudeString(nPlayer, nTarget)
				if nAttitude > 0:
						szText = "+" + szText
				# ExoticForPrint ("Attitude String = %s" % szAttitude)
				for szColor, szSearchString in self.ATTITUDE_DICT.items():
						if re.search(szSearchString, szAttitude):
								color = gc.getInfoTypeForString(szColor)
								szText = localText.changeTextColor(szText, color)
				iAnzCivs = len(self.ltPlayerRelations)
				if iAnzCivs < 9: szText = "<font=4>" + szText
				elif iAnzCivs < 14: szText = "<font=3>" + szText
				else: szText = "<font=2>" + szText
				szText += "</font>"
				return szText

		def handlePlusMinusToggle(self):
				#   ExoticForPrint ("Entered handlePlusMinusToggle")

				self.bGlancePlus = not self.bGlancePlus
				self.drawContents(False)

############################################
### BEGIN CHANGES ENHANCED INTERFACE MOD ###
############################################

		def initTradeTable(self):
				screen = self.getScreen()

				if (self.RES_SHOW_ACTIVE_TRADE):
						columns = (IconGrid.GRID_ICON_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN,
									IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_TEXT_COLUMN,
									IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_TEXT_COLUMN)
				else:
						columns = (IconGrid.GRID_ICON_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN,
											 IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_TEXT_COLUMN)
				self.NUM_RESOURCE_COLUMNS = len(columns) - 1

				gridX = self.MIN_LEFT_RIGHT_SPACE + 10
				gridY = self.MIN_TOP_BOTTOM_SPACE + self.RES_SURPLUS_HEIGHT + self.RES_PANEL_SPACE + self.TITLE_HEIGHT + 10
				gridWidth = self.W_SCREEN - self.MIN_LEFT_RIGHT_SPACE * 2 - 20
				gridHeight = self.H_SCREEN - self.MIN_TOP_BOTTOM_SPACE * 2 - self.RES_SURPLUS_HEIGHT - self.RES_PANEL_SPACE - self.TITLE_HEIGHT - 20

				self.resIconGridName = self.getNextWidgetName()
				self.resIconGrid = IconGrid.IconGrid(self.resIconGridName, screen, gridX, gridY, gridWidth, gridHeight, columns, True, self.SHOW_LEADER_NAMES, self.SHOW_ROW_BORDERS)

				self.resIconGrid.setGroupBorder(self.GROUP_BORDER)
				self.resIconGrid.setGroupLabelOffset(self.GROUP_LABEL_OFFSET)
				self.resIconGrid.setMinColumnSpace(self.MIN_COLUMN_SPACE)
				self.resIconGrid.setMinRowSpace(self.MIN_ROW_SPACE)

				self.leaderCol = 0
				self.surplusCol = 1
				self.usedCol = 2
				self.willTradeCol = 3
				self.wontTradeCol = 4
				self.canPayCol = 5
				self.activeExportCol = 6
				self.activeImportCol = 7
				self.payingCol = 8

				self.resIconGrid.setHeader(self.leaderCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_LEADER", ()))
				self.resIconGrid.setHeader(self.surplusCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_FOR_TRADE_2", ()))
				self.resIconGrid.setHeader(self.usedCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_NOT_FOR_TRADE_2", ()))
				self.resIconGrid.setHeader(self.willTradeCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_FOR_TRADE_2", ()))
				self.resIconGrid.setHeader(self.wontTradeCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_NOT_FOR_TRADE_2", ()))
				self.resIconGrid.setHeader(self.canPayCol, (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar()))
				self.resIconGrid.setTextColWidth(self.canPayCol, self.RES_GOLD_COL_WIDTH)

				if (self.RES_SHOW_ACTIVE_TRADE):
						self.resIconGrid.setHeader(self.activeExportCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_EXPORT", ()))
						self.resIconGrid.setHeader(self.activeImportCol, localText.getText("TXT_KEY_FOREIGN_ADVISOR_IMPORT", ()))
						self.resIconGrid.setHeader(self.payingCol, (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar()))
						self.resIconGrid.setTextColWidth(self.payingCol, self.RES_GOLD_COL_WIDTH)
				if (self.RES_SHOW_IMPORT_EXPORT_HEADER):
						self.resIconGrid.createColumnGroup("", 1)
						self.resIconGrid.createColumnGroup(localText.getText("TXT_KEY_FOREIGN_ADVISOR_EXPORT", ()), 2)
						self.resIconGrid.createColumnGroup(localText.getText("TXT_KEY_FOREIGN_ADVISOR_IMPORT", ()), 3)
						if (self.RES_SHOW_ACTIVE_TRADE):
								self.resIconGrid.createColumnGroup(localText.getText("TXT_KEY_FOREIGN_ADVISOR_ACTIVE", ()), 3)

				gridWidth = self.resIconGrid.getPrefferedWidth()
				gridHeight = self.resIconGrid.getPrefferedHeight()
				self.RES_LEFT_RIGHT_SPACE = (self.W_SCREEN - gridWidth - 20) / 2
				self.RES_TOP_BOTTOM_SPACE = (self.H_SCREEN - gridHeight - self.RES_SURPLUS_HEIGHT - self.RES_PANEL_SPACE - self.TITLE_HEIGHT - 20) / 2
				gridX = self.RES_LEFT_RIGHT_SPACE + 10
				gridY = self.RES_TOP_BOTTOM_SPACE + self.RES_SURPLUS_HEIGHT + self.RES_PANEL_SPACE + self.TITLE_HEIGHT + 10

				self.resIconGrid.setPosition(gridX, gridY)
				self.resIconGrid.setSize(gridWidth, gridHeight)
#     self.RES_LEFT_RIGHT_SPACE = self.MIN_LEFT_RIGHT_SPACE
#     self.RES_TOP_BOTTOM_SPACE = self.MIN_TOP_BOTTOM_SPACE

		def calculateSurplusPanelLayout(self):
				self.SURPLUS_X = self.RES_LEFT_RIGHT_SPACE
				self.SURPLUS_Y = self.RES_TOP_BOTTOM_SPACE
				self.SURPLUS_WIDTH = self.W_SCREEN - 2 * self.RES_LEFT_RIGHT_SPACE

				self.SURPLUS_ICONS_X = self.SURPLUS_X + 10
				if (self.RES_SHOW_SURPLUS_AMOUNT_ON_TOP):
						self.SURPLUS_TABLE_X = self.SURPLUS_ICONS_X + 15
						SURPLUS_VERTICAL_SPACING = (self.RES_SURPLUS_HEIGHT - self.RESOURCE_ICON_SIZE - self.TITLE_HEIGHT) / 2
						self.SURPLUS_ICONS_Y = self.SURPLUS_Y + SURPLUS_VERTICAL_SPACING + self.TITLE_HEIGHT
						self.SURPLUS_TABLE_Y = self.SURPLUS_ICONS_Y + (self.RESOURCE_ICON_SIZE - self.TABLE_CONTROL_HEIGHT) / 2 + 8
				else:
						self.SURPLUS_TABLE_X = self.SURPLUS_ICONS_X + 5
						SURPLUS_VERTICAL_SPACING = (self.RES_SURPLUS_HEIGHT - self.RESOURCE_ICON_SIZE - self.TABLE_CONTROL_HEIGHT
																				- self.TITLE_HEIGHT) / 2 + 3
						self.SURPLUS_ICONS_Y = self.SURPLUS_Y + SURPLUS_VERTICAL_SPACING + self.TITLE_HEIGHT
						self.SURPLUS_TABLE_Y = self.SURPLUS_ICONS_Y + self.RESOURCE_ICON_SIZE

				self.SURPLUS_CIRCLE_X_START = self.SURPLUS_TABLE_X + 4
				self.SURPLUS_CIRCLE_Y = self.SURPLUS_TABLE_Y + 5

		def drawResourceDeals(self, bInitial):
				screen = self.getScreen()
				activePlayer = gc.getPlayer(self.iActiveLeader)
				self.initTradeTable()

				# Find all the surplus resources
				tradeData = TradeData()
				tradeData.ItemType = TradeableItems.TRADE_RESOURCES
				listSurplus = []

				for iLoopBonus in range(gc.getNumBonusInfos()):
						tradeData.iData = iLoopBonus
						for iLoopPlayer in range(gc.getMAX_PLAYERS()):
								# PB Mod
								if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
										continue

								currentPlayer = gc.getPlayer(iLoopPlayer)
								if (currentPlayer.isAlive() and not currentPlayer.isBarbarian()
										and not currentPlayer.isMinorCiv()
										and gc.getTeam(currentPlayer.getTeam()).isHasMet(activePlayer.getTeam())
										and iLoopPlayer != self.iActiveLeader
										and activePlayer.canTradeItem(iLoopPlayer, tradeData, False)
												and activePlayer.getNumTradeableBonuses(iLoopBonus) > 1):
										listSurplus.append(iLoopBonus)
										break

				self.calculateSurplusPanelLayout()

				# Assemble the surplus panel
				self.mainAvailablePanel = self.getNextWidgetName()
				screen.addPanel(self.mainAvailablePanel, localText.getText("TXT_KEY_FOREIGN_ADVISOR_SURPLUS_RESOURCES", ()), "", False, True,
												self.SURPLUS_X, self.SURPLUS_Y, self.SURPLUS_WIDTH, self.RES_SURPLUS_HEIGHT, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				self.availableMultiList = self.getNextWidgetName()
				screen.addMultiListControlGFC(self.availableMultiList, "", self.SURPLUS_ICONS_X, self.SURPLUS_ICONS_Y, self.RESOURCE_ICON_SIZE *
																			len(listSurplus), self.RESOURCE_ICON_SIZE, 1, 32, 32, TableStyles.TABLE_STYLE_EMPTY)

				self.availableTable = self.getNextWidgetName()
				# add the circles behind the amounts
				if (self.RES_SHOW_SURPLUS_AMOUNT_ON_TOP):
						for iIndex in range(len(listSurplus)):
								screen.addDDSGFC(self.availableTable + "Circle" + str(iIndex), ArtFileMgr.getInterfaceArtInfo("WHITE_CIRCLE_40").getPath(),
																 self.SURPLUS_CIRCLE_X_START + iIndex * self.RESOURCE_ICON_SIZE, self.SURPLUS_CIRCLE_Y, 16, 16, WidgetTypes.WIDGET_GENERAL, -1, -1)

				# add the table showing the amounts
				screen.addTableControlGFC(self.availableTable, len(listSurplus), self.SURPLUS_TABLE_X, self.SURPLUS_TABLE_Y, len(listSurplus) *
																	self.RESOURCE_ICON_SIZE, self.TABLE_CONTROL_HEIGHT, False, False, 16, 16, TableStyles.TABLE_STYLE_EMPTY)

				# Add the bonuses to the surplus panel with their amount
				for iIndex in range(len(listSurplus)):
						#     screen.addCheckBoxGFCAt (self.mainAvailablePanel, "Foo" + str(iIndex), gc.getBonusInfo (listSurplus[iIndex]).getButton(), ArtFileMgr.getInterfaceArtInfo ("BUTTON_HILITE_SQUARE").getPath(), self.X_GLANCE_OFFSET + (self.RESOURCE_ICON_SIZE * iIndex), 10, 32, 32, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, listSurplus[iIndex], -1, ButtonStyles.BUTTON_STYLE_LABEL, False)
						screen.appendMultiListButton(self.availableMultiList, gc.getBonusInfo(listSurplus[iIndex]).getButton(), 0, WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, listSurplus[iIndex], -1, False)
						screen.setTableColumnHeader(self.availableTable, iIndex, u"", self.RESOURCE_ICON_SIZE)

						amount = activePlayer.getNumTradeableBonuses(listSurplus[iIndex])
						if (self.RES_SHOW_EXTRA_AMOUNT):
								amount = amount - 1

						if (self.RES_SHOW_SURPLUS_AMOUNT_ON_TOP):
								amountStr = u"<font=2>" + localText.changeTextColor(str(amount), gc.getInfoTypeForString("COLOR_YELLOW")) + "</font>"
						else:
								amountStr = u"<font=3>" + str(amount) + "</font>"
						screen.setTableText(self.availableTable, iIndex, 0, amountStr, "", WidgetTypes.WIDGET_GENERAL, -1, -1, 0)


#     # Assemble the panel that shows the trade table
				self.TABLE_PANEL_X = self.RES_LEFT_RIGHT_SPACE
				self.TABLE_PANEL_Y = self.SURPLUS_Y + self.RES_SURPLUS_HEIGHT + self.RES_PANEL_SPACE
				self.TABLE_PANEL_WIDTH = self.W_SCREEN - 2 * self.RES_LEFT_RIGHT_SPACE
				self.TABLE_PANEL_HEIGHT = self.H_SCREEN - self.TABLE_PANEL_Y - self.RES_TOP_BOTTOM_SPACE

				self.tradePanel = self.getNextWidgetName()
				screen.addPanel(self.tradePanel, localText.getText("TXT_KEY_FOREIGN_ADVISOR_TRADE_TABLE", ()), "", True, True, self.TABLE_PANEL_X,
												self.TABLE_PANEL_Y, self.TABLE_PANEL_WIDTH, self.TABLE_PANEL_HEIGHT, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				self.resIconGrid.createGrid()

				# find all players that need to be listed
				self.resIconGrid.clearData()
				tradeData = TradeData()
				tradeData.ItemType = TradeableItems.TRADE_RESOURCES
				currentRow = 0

				for iLoopPlayer in range(gc.getMAX_PLAYERS()):
						# PB Mod
						if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
								continue

						currentPlayer = gc.getPlayer(iLoopPlayer)
						if (currentPlayer.isAlive() and not currentPlayer.isBarbarian() and not currentPlayer.isMinorCiv()
								and gc.getTeam(currentPlayer.getTeam()).isHasMet(activePlayer.getTeam())
										and iLoopPlayer != self.iActiveLeader):
								message = ""
								if (not activePlayer.canTradeNetworkWith(iLoopPlayer)):
										message = localText.getText("TXT_KEY_FOREIGN_ADVISOR_NOT_CONNECTED", ())

								self.resIconGrid.appendRow(currentPlayer.getName(), message)
								self.resIconGrid.addIcon(currentRow, self.leaderCol, gc.getLeaderHeadInfo(currentPlayer.getLeaderType()).getButton(), WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer)
#         for i in range(4):
#           for iLoopBonus in range(gc.getNumBonusInfos()):
#             self.resIconGrid.addIcon( currentRow, i + 1, gc.getBonusInfo(iLoopBonus).getButton()
#                         , WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, iLoopBonus )
								for iLoopBonus in range(gc.getNumBonusInfos()):
										if (gc.getTeam(activePlayer.getTeam()).isGoldTrading() or gc.getTeam(currentPlayer.getTeam()).isGoldTrading()):
												sAmount = str(gc.getPlayer(iLoopPlayer).AI_maxGoldPerTurnTrade(self.iActiveLeader))
												self.resIconGrid.setText(currentRow, self.canPayCol, sAmount)

										tradeData.iData = iLoopBonus
										if (activePlayer.canTradeItem(iLoopPlayer, tradeData, False)):
												if (activePlayer.canTradeItem(iLoopPlayer, tradeData, (not currentPlayer.isHuman()))):  # surplus
														self.resIconGrid.addIcon(currentRow, self.surplusCol, gc.getBonusInfo(iLoopBonus).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, iLoopBonus)
												else:  # used
														self.resIconGrid.addIcon(currentRow, self.usedCol, gc.getBonusInfo(iLoopBonus).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, iLoopBonus)
										if (currentPlayer.canTradeItem(self.iActiveLeader, tradeData, False)):
												if (currentPlayer.canTradeItem(self.iActiveLeader, tradeData, (not currentPlayer.isHuman()))):  # will trade
														self.resIconGrid.addIcon(currentRow, self.willTradeCol, gc.getBonusInfo(iLoopBonus).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, iLoopBonus)
												else:  # won't trade
														self.resIconGrid.addIcon(currentRow, self.wontTradeCol, gc.getBonusInfo(iLoopBonus).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, iLoopBonus)
								if (self.RES_SHOW_ACTIVE_TRADE):
										amount = 0
										for iLoopDeal in range(gc.getGame().getIndexAfterLastDeal()):
												deal = gc.getGame().getDeal(iLoopDeal)
												if (deal.getFirstPlayer() == iLoopPlayer and deal.getSecondPlayer() == self.iActiveLeader
																and not deal.isNone()):
														for iLoopTradeItem in range(deal.getLengthFirstTrades()):
																tradeData2 = deal.getFirstTrade(iLoopTradeItem)
																if (tradeData2.ItemType == TradeableItems.TRADE_GOLD_PER_TURN):
																		amount += tradeData2.iData
																if (tradeData2.ItemType == TradeableItems.TRADE_RESOURCES):
																		self.resIconGrid.addIcon(currentRow, self.activeImportCol, gc.getBonusInfo(tradeData2.iData).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, tradeData2.iData)
														for iLoopTradeItem in range(deal.getLengthSecondTrades()):
																tradeData2 = deal.getSecondTrade(iLoopTradeItem)
																if (tradeData2.ItemType == TradeableItems.TRADE_GOLD_PER_TURN):
																		amount -= tradeData2.iData
																if (tradeData2.ItemType == TradeableItems.TRADE_RESOURCES):
																		self.resIconGrid.addIcon(currentRow, self.activeExportCol, gc.getBonusInfo(tradeData2.iData).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, tradeData2.iData)

												if (deal.getSecondPlayer() == iLoopPlayer and deal.getFirstPlayer() == self.iActiveLeader):
														for iLoopTradeItem in range(deal.getLengthFirstTrades()):
																tradeData2 = deal.getFirstTrade(iLoopTradeItem)
																if (tradeData2.ItemType == TradeableItems.TRADE_GOLD_PER_TURN):
																		amount -= tradeData2.iData
																if (tradeData2.ItemType == TradeableItems.TRADE_RESOURCES):
																		self.resIconGrid.addIcon(currentRow, self.activeExportCol, gc.getBonusInfo(tradeData2.iData).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, tradeData2.iData)
														for iLoopTradeItem in range(deal.getLengthSecondTrades()):
																tradeData2 = deal.getSecondTrade(iLoopTradeItem)
																if (tradeData2.ItemType == TradeableItems.TRADE_GOLD_PER_TURN):
																		amount += tradeData2.iData
																if (tradeData2.ItemType == TradeableItems.TRADE_RESOURCES):
																		self.resIconGrid.addIcon(currentRow, self.activeImportCol, gc.getBonusInfo(tradeData2.iData).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS, tradeData2.iData)
										if (amount != 0):
												self.resIconGrid.setText(currentRow, self.payingCol, str(amount))
								currentRow += 1
				self.resIconGrid.refresh()

		def scrollTradeTableUp(self):
				if (self.iScreen == self.SCREEN_DICT["BONUS"]):
						self.resIconGrid.scrollUp()
				elif (self.iScreen == self.SCREEN_DICT["TECH"]):
						self.techIconGrid.scrollUp()
				elif (self.iScreen == self.SCREEN_DICT["WAR"]):
						self.warIconGrid.scrollUp()

		def scrollTradeTableDown(self):
				if (self.iScreen == self.SCREEN_DICT["BONUS"]):
						self.resIconGrid.scrollDown()
				elif (self.iScreen == self.SCREEN_DICT["TECH"]):
						self.techIconGrid.scrollDown()
				elif (self.iScreen == self.SCREEN_DICT["WAR"]):
						self.warIconGrid.scrollDown()

		def drawTechDeals(self, bInitial):
				screen = self.getScreen()
				activePlayer = gc.getPlayer(self.iActiveLeader)
				self.initTechTable()

				# Assemble the panel
				TECH_PANEL_X = self.TECH_LEFT_RIGHT_SPACE
				TECH_PANEL_Y = self.TECH_TOP_BOTTOM_SPACE
				TECH_PANEL_WIDTH = self.W_SCREEN - 2 * self.TECH_LEFT_RIGHT_SPACE
				TECH_PANEL_HEIGHT = self.H_SCREEN - 2 * self.TECH_TOP_BOTTOM_SPACE

				self.tradePanel = self.getNextWidgetName()
				screen.addPanel(self.tradePanel, "", "", True, True, TECH_PANEL_X, TECH_PANEL_Y, TECH_PANEL_WIDTH, TECH_PANEL_HEIGHT, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				self.techIconGrid.createGrid()

				self.techIconGrid.clearData()
				tradeData = TradeData()
				tradeData.ItemType = TradeableItems.TRADE_TECHNOLOGIES
				currentRow = 0

				for iLoopPlayer in range(gc.getMAX_PLAYERS()):
						# PB Mod
						if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
								continue

						currentPlayer = gc.getPlayer(iLoopPlayer)
						if (currentPlayer.isAlive() and not currentPlayer.isBarbarian() and not currentPlayer.isMinorCiv()
								and gc.getTeam(currentPlayer.getTeam()).isHasMet(activePlayer.getTeam())
										and iLoopPlayer != self.iActiveLeader):
								message = ""
								if (not gc.getTeam(activePlayer.getTeam()).isTechTrading() and not gc.getTeam(currentPlayer.getTeam()).isTechTrading()):
										message = localText.getText("TXT_KEY_FOREIGN_ADVISOR_NO_TECH_TRADING", ())

								self.techIconGrid.appendRow(currentPlayer.getName(), message)
								self.techIconGrid.addIcon(currentRow, 0, gc.getLeaderHeadInfo(currentPlayer.getLeaderType()).getButton(), WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer)

								if (gc.getTeam(activePlayer.getTeam()).isGoldTrading() or gc.getTeam(currentPlayer.getTeam()).isGoldTrading()):
										sAmount = str(gc.getPlayer(iLoopPlayer).AI_maxGoldTrade(self.iActiveLeader))
										self.techIconGrid.setText(currentRow, 3, sAmount)

								if (gc.getTeam(activePlayer.getTeam()).isTechTrading() or gc.getTeam(currentPlayer.getTeam()).isTechTrading()):

										for iLoopTech in range(gc.getNumTechInfos()):

												tradeData.iData = iLoopTech
												if (activePlayer.canTradeItem(iLoopPlayer, tradeData, False) and activePlayer.getTradeDenial(iLoopPlayer, tradeData) == DenialTypes.NO_DENIAL):  # wants
														self.techIconGrid.addIcon(currentRow, 1, gc.getTechInfo(iLoopTech).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_TECH, iLoopTech)
												elif currentPlayer.canResearch(iLoopTech, False):
														self.techIconGrid.addIcon(currentRow, 2, gc.getTechInfo(iLoopTech).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_TECH, iLoopTech)
												if (currentPlayer.canTradeItem(self.iActiveLeader, tradeData, False)):
														if (currentPlayer.getTradeDenial(self.iActiveLeader, tradeData) == DenialTypes.NO_DENIAL):  # will trade
																self.techIconGrid.addIcon(currentRow, 4, gc.getTechInfo(iLoopTech).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_TECH, iLoopTech)
														else:  # won't trade
																self.techIconGrid.addIcon(currentRow, 5, gc.getTechInfo(iLoopTech).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_TECH, iLoopTech)
												elif (gc.getTeam(currentPlayer.getTeam()).isHasTech(iLoopTech) and activePlayer.canResearch(iLoopTech, False)):
														self.techIconGrid.addIcon(currentRow, 6, gc.getTechInfo(iLoopTech).getButton(), WidgetTypes.WIDGET_PEDIA_JUMP_TO_TECH, iLoopTech)

								currentRow += 1
				self.techIconGrid.refresh()

		# PAE 7.24 wer gegen wen in den Krieg ziehen wuerde
		def drawWarDeals(self, bInitial):
				screen = self.getScreen()
				activePlayer = gc.getPlayer(self.iActiveLeader)
				iActiveTeam = activePlayer.getTeam()
				self.initWarTable()

				self.tradePanel = self.getNextWidgetName()
				screen.addPanel(self.tradePanel, "", "", True, True, self.WAR_LEFT_RIGHT_SPACE, self.WAR_TOP_BOTTOM_SPACE,
						self.W_SCREEN - 2 * self.WAR_LEFT_RIGHT_SPACE, self.H_SCREEN - 2 * self.WAR_TOP_BOTTOM_SPACE, PanelStyles.PANEL_STYLE_MAIN_BLACK25)

				self.warIconGrid.createGrid()
				self.warIconGrid.clearData()

				# bekannte Voelker, je Team nur der erste Anfuehrer als Ziel
				lPlayers = []
				lTargets = []
				lTeams = []
				for iLoopPlayer in range(gc.getMAX_PLAYERS()):
						pLoopPlayer = gc.getPlayer(iLoopPlayer)
						if not pLoopPlayer.isAlive() or pLoopPlayer.isBarbarian() or pLoopPlayer.isMinorCiv():
								continue
						iLoopTeam = pLoopPlayer.getTeam()
						if iLoopTeam != iActiveTeam and not gc.getTeam(iLoopTeam).isHasMet(iActiveTeam):
								continue
						lPlayers.append(iLoopPlayer)
						if iLoopTeam not in lTeams:
								lTeams.append(iLoopTeam)
								lTargets.append((iLoopPlayer, iLoopTeam))

				tradeData = TradeData()
				tradeData.ItemType = TradeableItems.TRADE_WAR
				currentRow = 0

				for iLoopPlayer in lPlayers:
						pLoopPlayer = gc.getPlayer(iLoopPlayer)
						iLoopTeam = pLoopPlayer.getTeam()
						pLoopTeam = gc.getTeam(iLoopTeam)
						# Menschen und Vasallen lassen sich nicht anstiften
						if iLoopTeam == iActiveTeam or pLoopTeam.isHuman() or pLoopTeam.isAVassal():
								continue
						if self.bReduceOnSelectedLeaders and not iLoopPlayer in self.listSelectedLeaders:
								continue

						message = ""
						bAsk = not pLoopTeam.isAtWar(iActiveTeam)
						if not pLoopPlayer.AI_isWillingToTalk(self.iActiveLeader):
								message = localText.getText("TXT_KEY_MISC_REFUSES_TO_TALK", ())
								bAsk = False

						self.warIconGrid.appendRow(pLoopPlayer.getName(), message)
						self.warIconGrid.addIcon(currentRow, 0, gc.getLeaderHeadInfo(pLoopPlayer.getLeaderType()).getButton(), WidgetTypes.WIDGET_LEADERHEAD, iLoopPlayer)

						for (iTarget, iTargetTeam) in lTargets:
								if iTargetTeam == iLoopTeam:
										continue
								szButton = gc.getLeaderHeadInfo(gc.getPlayer(iTarget).getLeaderType()).getButton()
								if pLoopTeam.isAtWar(iTargetTeam):
										self.warIconGrid.addIcon(currentRow, 3, szButton, WidgetTypes.WIDGET_LEADERHEAD, iTarget)
								elif bAsk and iTargetTeam != iActiveTeam:
										tradeData.iData = iTargetTeam
										if pLoopPlayer.canTradeItem(self.iActiveLeader, tradeData, False):
												if pLoopPlayer.getTradeDenial(self.iActiveLeader, tradeData) == DenialTypes.NO_DENIAL:
														iColumn = 1
												else:
														iColumn = 2
												# Mouseover in CvGameUtils, Angreifer und Ziel in einer Zahl
												self.warIconGrid.addIcon(currentRow, iColumn, szButton, WidgetTypes.WIDGET_GENERAL, 500000 + iLoopPlayer * 1000 + iTarget)
						currentRow += 1
				self.warIconGrid.refresh()

		def initWarTable(self):
				screen = self.getScreen()

				# wenig Rand, volle Breite
				self.WAR_LEFT_RIGHT_SPACE = 8
				self.WAR_TOP_BOTTOM_SPACE = 60
				gridX = self.WAR_LEFT_RIGHT_SPACE + 10
				gridY = self.WAR_TOP_BOTTOM_SPACE + 10
				gridWidth = self.W_SCREEN - 2 * gridX
				gridHeight = self.H_SCREEN - 2 * gridY

				columns = (IconGrid.GRID_ICON_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN)
				self.warIconGridName = self.getNextWidgetName()
				self.warIconGrid = IconGrid.IconGrid(self.warIconGridName, screen, gridX, gridY, gridWidth, gridHeight, columns, True, self.SHOW_LEADER_NAMES, self.SHOW_ROW_BORDERS)

				self.warIconGrid.setGroupBorder(self.GROUP_BORDER)
				self.warIconGrid.setGroupLabelOffset(self.GROUP_LABEL_OFFSET)
				self.warIconGrid.setMinColumnSpace(self.MIN_COLUMN_SPACE)
				self.warIconGrid.setMinRowSpace(self.MIN_ROW_SPACE)

				self.warIconGrid.setHeader(1, localText.getText("TXT_KEY_FOREIGN_ADVISOR_WAR_JOIN", ()))
				self.warIconGrid.setHeader(2, localText.getText("TXT_KEY_FOREIGN_ADVISOR_WAR_REFUSE", ()))
				self.warIconGrid.setHeader(3, localText.getText("TXT_KEY_FOREIGN_ADVISOR_WAR_CURRENT", ()))

		def initTechTable(self):
				screen = self.getScreen()

				gridX = self.MIN_LEFT_RIGHT_SPACE + 10
				gridY = self.MIN_TOP_BOTTOM_SPACE + 10
				gridWidth = self.W_SCREEN - self.MIN_LEFT_RIGHT_SPACE * 2 - 20
				gridHeight = self.H_SCREEN - self.MIN_TOP_BOTTOM_SPACE * 2 - 20

				columns = (IconGrid.GRID_ICON_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_TEXT_COLUMN,
									 IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN, IconGrid.GRID_MULTI_LIST_COLUMN)
				self.techIconGridName = self.getNextWidgetName()
				self.techIconGrid = IconGrid.IconGrid(self.techIconGridName, screen, gridX, gridY, gridWidth, gridHeight, columns, self.TECH_USE_SMALL_ICONS, self.SHOW_LEADER_NAMES, self.SHOW_ROW_BORDERS)

				self.techIconGrid.setGroupBorder(self.GROUP_BORDER)
				self.techIconGrid.setGroupLabelOffset(self.GROUP_LABEL_OFFSET)
				self.techIconGrid.setMinColumnSpace(self.MIN_COLUMN_SPACE)
				self.techIconGrid.setMinRowSpace(self.MIN_ROW_SPACE)

				self.techIconGrid.setHeader(0, localText.getText("TXT_KEY_FOREIGN_ADVISOR_LEADER", ()))
				self.techIconGrid.setHeader(1, localText.getText("TXT_KEY_FOREIGN_ADVISOR_WANTS", ()))
				self.techIconGrid.setHeader(2, localText.getText("TXT_KEY_FOREIGN_ADVISOR_CAN_RESEARCH", ()))
				self.techIconGrid.setHeader(3, (u"%c" % gc.getCommerceInfo(CommerceTypes.COMMERCE_GOLD).getChar()))
				self.techIconGrid.setTextColWidth(3, self.TECH_GOLD_COL_WITH)
				self.techIconGrid.setHeader(4, localText.getText("TXT_KEY_FOREIGN_ADVISOR_FOR_TRADE_2", ()))
				self.techIconGrid.setHeader(5, localText.getText("TXT_KEY_FOREIGN_ADVISOR_NOT_FOR_TRADE_2", ()))
				self.techIconGrid.setHeader(6, localText.getText("TXT_KEY_FOREIGN_ADVISOR_CANT_TRADE", ()))

				gridWidth = self.techIconGrid.getPrefferedWidth()
				gridHeight = self.techIconGrid.getPrefferedHeight()
				self.TECH_LEFT_RIGHT_SPACE = (self.W_SCREEN - gridWidth - 20) / 2
				self.TECH_TOP_BOTTOM_SPACE = (self.H_SCREEN - gridHeight - 20) / 2
				gridX = self.TECH_LEFT_RIGHT_SPACE + 10
				gridY = self.TECH_TOP_BOTTOM_SPACE + 10

				self.techIconGrid.setPosition(gridX, gridY)
				self.techIconGrid.setSize(gridWidth, gridHeight)

##########################################
### END CHANGES ENHANCED INTERFACE MOD ###
##########################################

		# Handles the input for this screen...
		def handleInput(self, inputClass):
				if (inputClass.getNotifyCode() == NotifyCode.NOTIFY_CLICKED):
						if (inputClass.getButtonType() == WidgetTypes.WIDGET_LEADERHEAD):
								if (inputClass.getFlags() & MouseFlags.MOUSE_LBUTTONUP):
										self.iSelectedLeader = inputClass.getData1()
										if (self.iScreen == self.SCREEN_DICT["RELATIONS"]):
												self.iSelectedLeader2 = self.iSelectedLeader
												self.newSelection = True
										self.drawContents(False)
								elif (inputClass.getFlags() & MouseFlags.MOUSE_RBUTTONUP):
										if inputClass.getData1() != self.iActiveLeader:
												self.getScreen().hideScreen()
						elif (inputClass.getFunctionName() == self.GLANCE_BUTTON):
								self.handlePlusMinusToggle()
############################################
### BEGIN CHANGES ENHANCED INTERFACE MOD ###
############################################
						elif (inputClass.getButtonType() == WidgetTypes.WIDGET_GENERAL):
								if (inputClass.getData1() == self.SCROLL_TABLE_UP):
										self.scrollTradeTableUp()
								elif (inputClass.getData1() == self.SCROLL_TABLE_DOWN):
										self.scrollTradeTableDown()
						elif (inputClass.getButtonType() == WidgetTypes.WIDGET_PEDIA_JUMP_TO_BONUS):
								#       ExoticForPrint ("FOOOOOO!!!!")
								pass
##########################################
### END CHANGES ENHANCED INTERFACE MOD ###
##########################################
# PB Mod,  Button handling
						if (inputClass.getData1() == 301312):
								if (inputClass.getData2() == 1):
										# Extend selection by all contact of selected nation
										self.extendSelection(self.iSelectedLeader2, [0, 1, 2, 3, 4, 5], True)
										self.drawContents(False)

								elif (inputClass.getData2() == 2):
										# Draw relation lines for all trading partner
										(listPlayers, nNumPLayers) = self.getActiveDealsMap(self.iSelectedLeader2)
										if self.iShiftKeyDown == 1:
												self.listSelectedLeaders = []
												self.lastRemovedLeader = -1
										for j in range(nNumPLayers):
												if listPlayers[j][0] == 0:
														continue
												if listPlayers[j][0] in self.listSelectedLeaders:
														continue
												self.listSelectedLeaders.append(listPlayers[j][1])
										if not self.iSelectedLeader2 in self.listSelectedLeaders:
												self.listSelectedLeaders.append(self.iSelectedLeader2)
										self.drawContents(False)

								elif (inputClass.getData2() == 3):
										# Toggle white lines
										self.bShowRelationLines = not self.bShowRelationLines
										self.drawContents(False)

								elif (inputClass.getData2() == 4):
										# Toggle leader reducement
										self.bReduceOnSelectedLeaders = not self.bReduceOnSelectedLeaders
										self.drawContents(False)

								elif (inputClass.getData2() == 5):
										# Draw relation lines for all friendly nations (green/cyan/yellow/blue lines)
										self.extendSelection(self.iSelectedLeader2, [1, 2, 3, 4], True)
										self.drawContents(False)

								elif (inputClass.getData2() == 6):
										# Draw relation lines for neutral nations (white lines)
										self.extendSelection(self.iSelectedLeader2, [0], True)
										self.drawContents(False)

								elif (inputClass.getData2() == 7):
										# Draw relation lines for enemies (red lines)
										self.extendSelection(self.iSelectedLeader2, [5], True)
										self.drawContents(False)

								elif (inputClass.getData2() == 8):
										# Reduce selection on active player (or all if shift is pressed)
										(listPlayers, nNumPLayers) = self.getActiveDealsMap(self.iSelectedLeader2)
										if self.iShiftKeyDown == 0:
												self.listSelectedLeaders = []
												self.lastRemovedLeader = -1
										else:
												self.listSelectedLeaders = []
												self.extendSelection(self.iActiveLeader, [0, 1, 2, 3, 4, 5], True)
										self.getScreen().hide("SelectionCircle")
										self.drawContents(False)

				elif (inputClass.getNotifyCode() == NotifyCode.NOTIFY_LISTBOX_ITEM_SELECTED):
						if (inputClass.getFunctionName() + str(inputClass.getID()) == self.getWidgetName(self.DEBUG_DROPDOWN_ID)):
								CvUtil.pyPrint('debug dropdown event')
								szName = self.getWidgetName(self.DEBUG_DROPDOWN_ID)
								iIndex = self.getScreen().getSelectedPullDownID(szName)
								#self.iActiveLeader = self.getScreen().getPullDownData(szName, iIndex)
								self.iSelectedLeader = self.getScreen().getPullDownData(szName, iIndex)
								if (self.iScreen == self.SCREEN_DICT["RELATIONS"]):
										self.iSelectedLeader2 = self.iSelectedLeader
										self.newSelection = True
										if self.iSelectedLeader2 == self.iActiveLeader:
												self.listSelectedLeaders = []
												self.listSelectedLeaders.append(self.iSelectedLeader2)
												self.lastRemovedLeader = -1
								self.drawContents(False)
				elif (inputClass.getNotifyCode() == NotifyCode.NOTIFY_CHARACTER):
						if (inputClass.getData() == int(InputTypes.KB_LSHIFT) or inputClass.getData() == int(InputTypes.KB_RSHIFT)):
								self.iShiftKeyDown = inputClass.getID()

				return 0
