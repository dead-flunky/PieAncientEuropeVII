# Sid Meier's Civilization 4
# Sid Meier's Civilization 4
# Copyright Firaxis Games 2006
##
# CvEventManager
# This class is passed an argsList from CvAppInterface.onEvent
# The argsList can contain anything from mouse location to key info
# The EVENTLIST that are being notified can be found
# ---------------------
# Edited by Pie, Austria since 2010

#####################
# ColorTypes()
# 1,3 = schwarz
# 2 = weiss
# 4 = dunkelgrau
# 5,6 = grau
# 7 = rot
# 8 = gruen
# 9 = blau
# 10 = tuerkis
# 11 = gelb
# 12 = lila
# 13 = orange
# 14 = graublau
#####################
import os
# import sys
# import pickle
# import math
# import re
# import itertools  # faster repeating of stuff

from CvPythonExtensions import (CyGlobalContext, CyTranslator, plotXY, CyGameTextMgr,
								DomainTypes, InputTypes, ColorTypes, CyMap, UnitAITypes, CommandTypes,
								CyInterface, DirectionTypes, CyPopupInfo, ButtonPopupTypes,
								CyGame, CyEngine, CyAudioGame, MissionTypes, FontSymbols, PlotTypes,
								InterfaceDirtyBits, InterfaceMessageTypes, GameOptionTypes, UnitTypes,
								EventContextTypes, getChtLvl, plotDirection, MissionAITypes, RouteTypes,
								PlayerTypes, CyCamera, NotifyCode, PlayerOptionTypes, ControlTypes,
								CommerceTypes, YieldTypes)
import CvUtil
if not CvUtil.isPitbossHost():
	from CvPythonExtensions import CyGInterfaceScreen
if CvUtil.isPitbossHost():
	from CvPythonExtensions import CyPitboss




import CvScreensInterface
import CvDebugTools
import PyHelpers
import Popup as PyPopup
import CvCameraControls
import CvTopCivs
import CvAdvisorUtils
# import CvWBPopups
# import CvWorldBuilderScreen
# import CvTechChooser
from ScreenInput import ScreenInput
import CvScreenEnums
import time

# Updater Mod (by Ramk, Flunky, Rob Anybody)
#import CvModUpdaterScreen
# Updater Mod END

### Starting points part 1 (by The_J) ###
import StartingPointsUtil

# OOS Logging Tool by Gerikes
import OOSLogger

## Platy WorldBuilder ##
import WBCityEditScreen
import WBUnitScreen
import WBPlayerScreen
import WBGameDataScreen
import WBPlotScreen
import CvPlatyBuilderScreen
## Platy WorldBuilder ##

# PAE River Tiles / navigable rivers (Ramk)
#import CvRiverUtil
# Trade and cultivation (Pie, Boggy, Flunky)
import PAE_Trade
import PAE_Cultivation
import PAE_Christen
import PAE_Barbaren
import PAE_Mercenaries
import PAE_City
import PAE_Unit
import PAE_Sklaven
import PAE_Vassal
import PAE_Disasters
import PAE_Turn_Features
import PAE_RenameCIVs
import PAE_FreeLeader
import PAE_StartBonus
import PAE_Lists as L

# Flunky: Scenario files
import PeloponnesianWar
import PeloponnesianWarKeinpferd
import Schmelz
import FirstPunicWar
import SecondPunicWar
import Diadochi_JD
import EurasiaXXXLCivs
import WegDerGoten

# +++++++++++++++++++++
# Diverse Einstellungen
# +++++++++++++++++++++

# folder name
PAEMod = "Pie'sAncientEurope"

# Modernisierungen sollen mit automatischen Pfaden erstellt werden
# falls deaktivert, sollte im XML BUILD_PATH bei UNIT_WORKER eingebaut werden
bAutomatischePfade = True

# PB Mod
# PAE 7.24: Schalter jetzt PAE_PBMOD in GlobalDefinesAlt.xml, Abfrage mit CvUtil.isPBMod

# Civ4 shell funktioniert nicht auf dem PB Server, ist sowieso primär als Debugtool nötig
# Ungetestet, ob das Abfragen so funktioniert
# Flag to enable Civ4 shell (See Extras/Pyconsole).
# Note that the flag will also be used to enable/disable
# other debugging features of Ramkhamhaeng
CIV4_SHELL = False
RAMK_EXTENDED_DEBUG = False
RAMK_WRAP_FUNCTIONS = False
if CIV4_SHELL and not CvUtil.isPBMod():
		import Civ4ShellBackend
		civ4Console = Civ4ShellBackend.Server(tcp_port=3333)

if RAMK_EXTENDED_DEBUG and not CvUtil.isPBMod():
		# Ramk - Redirect exception handler
		import ExtendedDebug
		ExtendedDebug.init_extended_debug()  # Made game very slow!

gc = CyGlobalContext()
localText = CyTranslator()
PyPlayer = PyHelpers.PyPlayer
PyInfo = PyHelpers.PyInfo
PyCity = PyHelpers.PyCity
PyGame = PyHelpers.PyGame

iPlayerOptionCheck = 0  # Triggers for == 1, decrements for >= 0 -- From PB Mod

# PAE Debug Marks
bPAETimeCheck = False   # Civilization.ini: LoggingEnable=1, Log file: PythonDbg.log
bPAEDebugMark1 = False # onEndGameTurn
bPAEDebugMark2 = False # onBeginPlayerTurn
bPAEDebugMark3 = False # onEndPlayerTurn
bPAEDebugMark4 = False # onCombatResult
bPAEDebugMark5 = False # onBuildingBuilt
bPAEDebugMark6 = False # onUnitMove
bPAEDebugMark7 = False # onUnitBuilt
bPAEDebugMark8 = False # onUnitPillage
bPAEDebugMark9 = False # onCityAcquired
bPAEDebugMark10 = False # onCityDoTurn

###################################################


class CvEventManager:

		def __init__(self):
				self.bGameTurnProcessing = False
				self.latestPlayerEndsTurn = 0  # Used to find latest human player before turn ends
				self.pbServerChatMessage = ""
				#################### ON EVENT MAP ######################
				# print "EVENTMANAGER INIT"
				# In CvEventManager.__init__:
				if not CvUtil.isPBMod(): # Siehe Civ4 shell weiter oben
					if CIV4_SHELL:
							self.glob = globals()
							self.loc = locals()
							civ4Console.init()

				# PAE - Show message which player is on turn
				self.bPAE_ShowMessagePlayerTurn = False
				self.iPAE_ShowMessagePlayerHumanID = 0

				# PAE - River tiles
				# The plot tiles require some initialisation at
				# game startup, but the setup fails if it will be
				# done into onLoadGame. Use same solution like
				# FinalFrontier. Comment about this flag/issue in FF:
				# Used when loading, since the order is wonky and trying to update display in onLoad 'splodes

				self.bRiverTiles_NeedUpdate = False
				self.bRiverTiles_WaitOnMainInterface = False
				# PAE - River tiles end

				self.bCtrl = False
				self.bShift = False
				self.bAlt = False
				self.bAllowCheats = False

				# OnEvent Enums
				self.EventLButtonDown = 1
				self.EventLcButtonDblClick = 2
				self.EventRButtonDown = 3
				self.EventBack = 4
				self.EventForward = 5
				self.EventKeyDown = 6
				self.EventKeyUp = 7

				# self.__LOG_MOVEMENT = 1
				# self.__LOG_BUILDING = 1
				# self.__LOG_COMBAT = 1
				# self.__LOG_CONTACT = 1
				# self.__LOG_IMPROVEMENT = 1
				# self.__LOG_CITYLOST = 1
				# self.__LOG_CITYBUILDING = 1
				# self.__LOG_TECH = 1
				# self.__LOG_UNITBUILD = 1
				# self.__LOG_UNITKILLED = 1
				# self.__LOG_UNITLOST = 1
				# self.__LOG_UNITPROMOTED = 1
				# self.__LOG_UNITSELECTED = 1
				# self.__LOG_UNITPILLAGE = 1
				# self.__LOG_GOODYRECEIVED = 1
				# self.__LOG_GREATPERSON = 1
				# self.__LOG_RELIGION = 1
				# self.__LOG_RELIGIONSPREAD = 1
				# self.__LOG_GOLDENAGE = 1
				# self.__LOG_ENDGOLDENAGE = 1
				# self.__LOG_WARPEACE = 1
				# self.__LOG_PUSH_MISSION = 1

				self.__LOG_MOVEMENT = 0
				self.__LOG_BUILDING = 0
				self.__LOG_COMBAT = 0
				self.__LOG_CONTACT = 0
				self.__LOG_IMPROVEMENT = 0
				self.__LOG_CITYLOST = 0
				self.__LOG_CITYBUILDING = 0
				self.__LOG_TECH = 0
				self.__LOG_UNITBUILD = 0
				self.__LOG_UNITKILLED = 0
				self.__LOG_UNITLOST = 0
				self.__LOG_UNITPROMOTED = 0
				self.__LOG_UNITSELECTED = 0
				self.__LOG_UNITPILLAGE = 0
				self.__LOG_GOODYRECEIVED = 0
				self.__LOG_GREATPERSON = 0
				self.__LOG_RELIGION = 0
				self.__LOG_RELIGIONSPREAD = 0
				self.__LOG_GOLDENAGE = 0
				self.__LOG_ENDGOLDENAGE = 0
				self.__LOG_WARPEACE = 0
				self.__LOG_PUSH_MISSION = 0

				# EVENTLIST
				self.EventHandlerMap = {
						'mouseEvent': self.onMouseEvent,
						'kbdEvent': self.onKbdEvent,
						'ModNetMessage': self.onModNetMessage,
						'Init': self.onInit,
						'Update': self.onUpdate,
						'UnInit': self.onUnInit,
						'OnSave': self.onSaveGame,
						'OnPreSave': self.onPreSave,
						'OnLoad': self.onLoadGame,
						'GameStart': self.onGameStart,
						'GameEnd': self.onGameEnd,
						'plotRevealed': self.onPlotRevealed,
						'plotFeatureRemoved': self.onPlotFeatureRemoved,
						'plotPicked': self.onPlotPicked,
						'nukeExplosion': self.onNukeExplosion,
						'gotoPlotSet': self.onGotoPlotSet,
						'BeginGameTurn': self.onBeginGameTurn,
						'EndGameTurn': self.onEndGameTurn,
						'BeginPlayerTurn': self.onBeginPlayerTurn,
						'EndPlayerTurn': self.onEndPlayerTurn,
						'endTurnReady': self.onEndTurnReady,
						'combatResult': self.onCombatResult,
						'combatLogCalc': self.onCombatLogCalc,
						'combatLogHit': self.onCombatLogHit,
						'improvementBuilt': self.onImprovementBuilt,
						'improvementDestroyed': self.onImprovementDestroyed,
						'routeBuilt': self.onRouteBuilt,
						'firstContact': self.onFirstContact,
						'cityBuilt': self.onCityBuilt,
						'cityRazed': self.onCityRazed,
						'cityAcquired': self.onCityAcquired,
						'cityAcquiredAndKept': self.onCityAcquiredAndKept,
						'cityLost': self.onCityLost,
						'cultureExpansion': self.onCultureExpansion,
						'cityGrowth': self.onCityGrowth,
						'cityDoTurn': self.onCityDoTurn,
						'cityBuildingUnit': self.onCityBuildingUnit,
						'cityBuildingBuilding': self.onCityBuildingBuilding,
						'cityRename': self.onCityRename,
						'cityHurry': self.onCityHurry,
						'selectionGroupPushMission': self.onSelectionGroupPushMission,
						'unitMove': self.onUnitMove,
						'unitSetXY': self.onUnitSetXY,
						'unitCreated': self.onUnitCreated,
						'unitBuilt': self.onUnitBuilt,
						'unitKilled': self.onUnitKilled,
						'unitLost': self.onUnitLost,
						'unitPromoted': self.onUnitPromoted,
						'unitSelected': self.onUnitSelected,
						'UnitRename': self.onUnitRename,
						'unitPillage': self.onUnitPillage,
						'unitSpreadReligionAttempt': self.onUnitSpreadReligionAttempt,
						'unitGifted': self.onUnitGifted,
						'unitBuildImprovement': self.onUnitBuildImprovement,
						'goodyReceived': self.onGoodyReceived,
						'greatPersonBorn': self.onGreatPersonBorn,
						'buildingBuilt': self.onBuildingBuilt,
						'projectBuilt': self.onProjectBuilt,
						'techAcquired': self.onTechAcquired,
						'techSelected': self.onTechSelected,
						'religionFounded': self.onReligionFounded,
						'religionSpread': self.onReligionSpread,
						'religionRemove': self.onReligionRemove,
						'corporationFounded': self.onCorporationFounded,
						'corporationSpread': self.onCorporationSpread,
						'corporationRemove': self.onCorporationRemove,
						'goldenAge': self.onGoldenAge,
						'endGoldenAge': self.onEndGoldenAge,
						'chat': self.onChat,
						'victory': self.onVictory,
						'vassalState': self.onVassalState,
						'changeWar': self.onChangeWar,
						'setPlayerAlive': self.onSetPlayerAlive,
						'playerChangeStateReligion': self.onPlayerChangeStateReligion,
						'playerGoldTrade': self.onPlayerGoldTrade,
						'windowActivation': self.onWindowActivation,
						'gameUpdate': self.onGameUpdate,    # sample generic event
				}

				################## Events List ###############################
				#
				# Dictionary of Events, indexed by EventID (also used at popup context id)
				#   entries have name, beginFunction, applyFunction [, randomization weight...]
				#
				# Normal events first, random events after
				#
				################## Events List ###############################
				# BTS Original
				# self.Events={
				#  CvUtil.EventEditCityName : ('EditCityName', self.__eventEditCityNameApply, self.__eventEditCityNameBegin),
				#  CvUtil.EventEditCity : ('EditCity', self.__eventEditCityApply, self.__eventEditCityBegin),
				#  CvUtil.EventPlaceObject : ('PlaceObject', self.__eventPlaceObjectApply, self.__eventPlaceObjectBegin),
				#  CvUtil.EventAwardTechsAndGold: ('AwardTechsAndGold', self.__eventAwardTechsAndGoldApply, self.__eventAwardTechsAndGoldBegin),
				#  CvUtil.EventEditUnitName : ('EditUnitName', self.__eventEditUnitNameApply, self.__eventEditUnitNameBegin),
				#  CvUtil.EventWBAllPlotsPopup : ('WBAllPlotsPopup', self.__eventWBAllPlotsPopupApply, self.__eventWBAllPlotsPopupBegin),
				#  CvUtil.EventWBLandmarkPopup : ('WBLandmarkPopup', self.__eventWBLandmarkPopupApply, self.__eventWBLandmarkPopupBegin),
				#  CvUtil.EventWBScriptPopup : ('WBScriptPopup', self.__eventWBScriptPopupApply, self.__eventWBScriptPopupBegin),
				#  CvUtil.EventWBStartYearPopup : ('WBStartYearPopup', self.__eventWBStartYearPopupApply, self.__eventWBStartYearPopupBegin),
				#  CvUtil.EventShowWonder: ('ShowWonder', self.__eventShowWonderApply, self.__eventShowWonderBegin),
				# }
				## Platy WorldBuilder ##
				self.Events = {
						CvUtil.EventEditCityName: ('EditCityName', self.__eventEditCityNameApply, self.__eventEditCityNameBegin),
						CvUtil.EventPlaceObject: ('PlaceObject', self.__eventPlaceObjectApply, self.__eventPlaceObjectBegin),
						CvUtil.EventAwardTechsAndGold: ('AwardTechsAndGold', self.__eventAwardTechsAndGoldApply, self.__eventAwardTechsAndGoldBegin),
						CvUtil.EventEditUnitName: ('EditUnitName', self.__eventEditUnitNameApply, self.__eventEditUnitNameBegin),
						CvUtil.EventWBLandmarkPopup: ('WBLandmarkPopup', self.__eventWBLandmarkPopupApply, self.__eventWBScriptPopupBegin),
						CvUtil.EventShowWonder: ('ShowWonder', self.__eventShowWonderApply, self.__eventShowWonderBegin),
						1111: ('WBPlayerScript', self.__eventWBPlayerScriptPopupApply, self.__eventWBScriptPopupBegin),
						2222: ('WBCityScript', self.__eventWBCityScriptPopupApply, self.__eventWBScriptPopupBegin),
						3333: ('WBUnitScript', self.__eventWBUnitScriptPopupApply, self.__eventWBScriptPopupBegin),
						4444: ('WBGameScript', self.__eventWBGameScriptPopupApply, self.__eventWBScriptPopupBegin),
						5555: ('WBPlotScript', self.__eventWBPlotScriptPopupApply, self.__eventWBScriptPopupBegin),
				}
				## Platy WorldBuilder ##

#################### EVENT STARTERS ######################
		def handleEvent(self, argsList):
				'EventMgr entry point'
				# extract the last 6 args in the list, the first arg has already been consumed
				self.origArgsList = argsList  # point to original
				tag = argsList[0]        # event type string
				idx = len(argsList)-6
				self.bDbg, bDummy, self.bAlt, self.bCtrl, self.bShift, self.bAllowCheats = argsList[idx:]
				ret = 0
				if tag in self.EventHandlerMap:
						fxn = self.EventHandlerMap[tag]
						ret = fxn(argsList[1:idx])
				return ret

#################### EVENT APPLY ######################
		def beginEvent(self, context, argsList=-1):
				'Begin Event'
				entry = self.Events[context]
				return entry[2](argsList)

		def applyEvent(self, argsList):
				'Apply the effects of an event '
				context, playerID, netUserData, popupReturn = argsList

				# PAE, Popup mit DDS
				if context == 4000: return

				if context == CvUtil.PopupTypeEffectViewer:
						return CvDebugTools.g_CvDebugTools.applyEffectViewer(playerID, netUserData, popupReturn)

				entry = self.Events[context]

				if context not in CvUtil.SilentEvents:
						self.reportEvent(entry, context, (playerID, netUserData, popupReturn))
				return entry[1](playerID, netUserData, popupReturn)   # the apply function

		def reportEvent(self, entry, context, argsList):
				'Report an Event to Events.log '
				if gc.getGame().getActivePlayer() != -1:
						message = "DEBUG Event: %s (%s)" % (entry[0], gc.getActivePlayer().getName())
						CyInterface().addImmediateMessage(message, "")
						CvUtil.pyPrint(message)
				return 0

#################### ON EVENTS ######################
		def onKbdEvent(self, argsList):
				'keypress handler - return 1 if the event was consumed'

				eventType, key, mx, my, px, py = argsList
				# game = gc.getGame()

				if self.bAllowCheats:
						# notify debug tools of input to allow it to override the control
						argsList = (eventType, key, self.bCtrl, self.bShift, self.bAlt, mx, my, px, py, gc.getGame().isGameMultiPlayer())
						if CvDebugTools.g_CvDebugTools.notifyInput(argsList):
								return 0

				if eventType == self.EventKeyDown:
						theKey = int(key)

# From FfH-Mod: by Kael 07/05/2008
						if theKey == int(InputTypes.KB_LEFT):
								if self.bCtrl:
										CyCamera().SetBaseTurn(CyCamera().GetBaseTurn() - 45.0)
										return 1
								elif self.bShift:
										CyCamera().SetBaseTurn(CyCamera().GetBaseTurn() - 10.0)
										return 1

						if theKey == int(InputTypes.KB_RIGHT):
								if self.bCtrl:
										CyCamera().SetBaseTurn(CyCamera().GetBaseTurn() + 45.0)
										return 1
								elif self.bShift:
										CyCamera().SetBaseTurn(CyCamera().GetBaseTurn() + 10.0)
										return 1
# From FfH: End

# PAE Spieler am Zug Message aktivieren/deaktvieren: STRG+P / CTRL+P --
						if theKey == int(InputTypes.KB_P):
								if self.bCtrl:
										if self.bPAE_ShowMessagePlayerTurn:
												self.bPAE_ShowMessagePlayerTurn = False
												CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_PAE_CIV_TURN_DEACTIVATED", ("",)), None, 2, None, ColorTypes(14), 0, 0, False, False)
										else:
												self.bPAE_ShowMessagePlayerTurn = True
												self.iPAE_ShowMessagePlayerHumanID = gc.getGame().getActivePlayer()
												CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_PAE_CIV_TURN_ACTIVATED", ("",)), None, 2, None, ColorTypes(14), 0, 0, False, False)
										return 1

# 7.19.2 Strg-M schaltet die Musik, Musik-Knopf mitschalten, Taste nicht verbrauchen
						if theKey == int(InputTypes.KB_M) and self.bCtrl:
								CvScreensInterface.mainInterface.toggleMusicOff()

# PAE Go To City Mode (geht nur sporadisch, keine Ahnung wieso)
						#if theKey == int(InputTypes.KB_H):
						#		iPlayer = gc.getGame().getActivePlayer()
						#		if gc.getPlayer(iPlayer).isTurnActive():
						#			iRange = CyMap().plot(px, py).getNumUnits()
						#			for i in range(iRange):
						#				unit = CyMap().plot(px, py).getUnit(i)
						#				if not unit.isNone() and unit.IsSelected() and unit.getOwner() == iPlayer:
						#						PAE_Unit.onModNetMessage((773, -1, -1, unit.getOwner(), unit.getID()))
						#						return 1

						CvCameraControls.g_CameraControls.handleInput(theKey)

## AI AutoPlay ##
						if CyGame().getAIAutoPlay():
								if theKey == int(InputTypes.KB_SPACE) or theKey == int(InputTypes.KB_ESCAPE):
										CyGame().setAIAutoPlay(0)
										return 1
## AI AutoPlay ##

## Break Endless AI Turn by Xyth ##
						if theKey == int(InputTypes.KB_C) and self.bCtrl:
							for iPlayer in xrange(gc.getMAX_PLAYERS()):
								pPlayer = gc.getPlayer(iPlayer)
								if not pPlayer.isNone():
									if pPlayer.isTurnActive():
										self.BreakEndlessAITurn(iPlayer)
										return 1
## Break Endless AI Turn ##

# Ronnar (CIV COL): EventTriggerMenu START
# Shift+Ctrl+E in cheat mode
						if( theKey == int(InputTypes.KB_E) and self.bShift and self.bCtrl and self.bAllowCheats) :
							iPlayer = gc.getGame().getActivePlayer()
							popupInfo = CyPopupInfo()
							popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
							popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_SELECT_EVENT",()))
							popupInfo.setData1(iPlayer)
							popupInfo.setOnClickedPythonCallback("selectOneEvent")
							for i in range(gc.getNumEventTriggerInfos()):
								trigger = gc.getEventTriggerInfo(i)
								popupInfo.addPythonButton(str(trigger.getType()), "")
							popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ()), "")
							
							popupInfo.addPopup(iPlayer)
# Ronnar: EventTriggerMenu END

						if self.bAllowCheats:
								# Shift - T (Debug - No MP)
								if theKey == int(InputTypes.KB_T):
										if self.bShift:
												self.beginEvent(CvUtil.EventAwardTechsAndGold)
												# self.beginEvent(CvUtil.EventCameraControlPopup)
												return 1

								elif theKey == int(InputTypes.KB_W):
										if self.bShift and self.bCtrl:
												self.beginEvent(CvUtil.EventShowWonder)
												return 1

								# Shift - ] (Debug - currently mouse-overd unit, health += 10
								elif theKey == int(InputTypes.KB_LBRACKET) and self.bShift:
										unit = CyMap().plot(px, py).getUnit(0)
										if not unit.isNone():
												d = min(unit.maxHitPoints()-1, unit.getDamage() + 10)
												unit.setDamage(d, PlayerTypes.NO_PLAYER)

								# Shift - [ (Debug - currently mouse-overd unit, health -= 10
								elif theKey == int(InputTypes.KB_RBRACKET) and self.bShift:
										unit = CyMap().plot(px, py).getUnit(0)
										if not unit.isNone():
												d = max(0, unit.getDamage() - 10)
												unit.setDamage(d, PlayerTypes.NO_PLAYER)

								elif theKey == int(InputTypes.KB_F1):
										# Das hier ist im PB Fork für PAE6.17 ausgeklammert; Grund unklar - vermutlich ein Problem mit dem Import ?
										# Unklar ob das Ausklammern mit Anfrage funktioniert
										if not CvUtil.isPBMod():
												if self.bShift and self.bAlt:
														CyInterface().addImmediateMessage("BEGIN Python file optimization", "")
														import ResolveConstantFunctions
														ResolveConstantFunctions.main(True)
														CyInterface().addImmediateMessage("END Python file optimization", "")
														return 1
												elif self.bShift:
														CvScreensInterface.replayScreen.showScreen(False)
														return 1
												# don't return 1 unless you want the input consumed
										# Beibehalten von möglich viel des ursprünglichen Codes, diese Option scheint zu funktioieren
										if CvUtil.isPBMod():
												if self.bShift:
													CvScreensInterface.replayScreen.showScreen(False)
													return 1
												# don't return 1 unless you want the input consumed

								elif theKey == int(InputTypes.KB_F2):
										# Das hier ist im PB Fork für PAE6.17 ausgeklammert; Grund unklar - vermutlich ein Problem mit dem Import ?
										# Unklar ob das Ausklammern mit Anfrage funktioniert
										if not CvUtil.isPBMod():
												if self.bShift and self.bAlt:
														import remote_pdb
														remote_pdb.RemotePdb("127.0.0.1", 4444).set_trace()
														return 1
												elif self.bShift:
														# import CvDebugInfoScreen
														CvScreensInterface.showDebugInfoScreen()
														return 1
												
										# Beibehalten von möglich viel des ursprünglichen Codes, diese Option scheint zu funktioieren
										if CvUtil.isPBMod():
												if self.bShift:
													CvScreensInterface.showDebugInfoScreen()
													return 1


								elif theKey == int(InputTypes.KB_F3):
										if self.bShift:
												CvScreensInterface.showDanQuayleScreen(())
												return 1

								elif theKey == int(InputTypes.KB_F4):
										if self.bShift:
												CvScreensInterface.showUnVictoryScreen(())
												return 1

				return 0

		def onModNetMessage(self, argsList):
				'Called whenever CyMessageControl().sendModNetMessage() is called - this is all for you modders!'

				iData1, iData2, iData3, iData4, iData5 = argsList
				# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("onModNetMessage: ",iData1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				# print "Modder's net message!"
				CvUtil.pyPrint('onModNetMessage')

				# PB Mod, assemble chat message.
				if CvUtil.isPBMod():
						chatFlags = (iData5 >> 24) & 0x7F
						if (chatFlags & 0x70) == 0x70:
							try:
								# Convert sign flags back into 32th bit
								if iData1 < 0: iData1 = -iData1 | 0x80000000
								if iData2 < 0: iData2 = -iData2 | 0x80000000
								if iData3 < 0: iData3 = -iData3 | 0x80000000
								if iData4 < 0: iData4 = -iData4 | 0x80000000

								if (chatFlags & 0x04) == 0x04:
									# Begin of new message
									self.pbServerChatMessage = ""

								if iData1 != 0:
									self.pbServerChatMessage += "%c%c%c%c" %(
										chr((iData1 >> 0) & 0xFF),
										chr((iData1 >> 8) & 0xFF),
										chr((iData1 >> 16) & 0xFF),
										chr((iData1 >> 24) & 0xFF))
								if iData2 != 0:
									self.pbServerChatMessage += "%c%c%c%c" %(
										chr((iData2 >> 0) & 0xFF),
										chr((iData2 >> 8) & 0xFF),
										chr((iData2 >> 16) & 0xFF),
										chr((iData2 >> 24) & 0xFF))
								if iData3 != 0:
									self.pbServerChatMessage += "%c%c%c%c" %(
										chr((iData3 >> 0) & 0xFF),
										chr((iData3 >> 8) & 0xFF),
										chr((iData3 >> 16) & 0xFF),
										chr((iData3 >> 24) & 0xFF))
								if iData4 != 0:
									self.pbServerChatMessage += "%c%c%c%c" %(
										chr((iData4 >> 0) & 0xFF),
										chr((iData4 >> 8) & 0xFF),
										chr((iData4 >> 16) & 0xFF),
										chr((iData4 >> 24) & 0xFF))
								if (iData5 & 0x00FFFFFF) != 0:
									self.pbServerChatMessage += "%c%c%c" %(
										chr((iData5 >> 0) & 0xFF),
										chr((iData5 >> 8) & 0xFF),
										chr((iData5 >> 16) & 0xFF))

								if (chatFlags & 0x08) == 0x08:
									# End of message
									msg_u = self.pbServerChatMessage.rstrip().decode('utf-8')
									# CvUtil.pyPrint('Final chat message: ' + msg_u)
									self.pbServerChatMessage = ""

									sounds = ["AS2D_CHAT",
											"AS2D_PING",
											"AS2D_WELOVEKING",  # ^^
											"AS2D_DECLAREWAR"]
									sound = sounds[chatFlags & 0x03]

									if not CyGame().isPitbossHost():
										# Use unicode msg_u with cp1252 charset
										sColor = localText.getText("[COLOR_WARNING_TEXT]", ())
										color_msg = u"%sPitboss:</color> %s" % (sColor, msg_u)
										CyInterface().addImmediateMessage(color_msg, sound)

							except Exception, e:
								CvUtil.pyPrint("Chat message decoding failed. Error: %s" % (e,))

				
				# iData1 = iMessageID (!)

				# Inquisitor
				if iData1 == 665:
						pPlot = CyMap().plot(iData2, iData3)
						pCity = pPlot.getPlotCity()
						# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Inquisitor iData4: ",iData4)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_City.doInquisitorPersecution(pCity, pUnit)
				# Horse down
				elif iData1 == 666:
						# pPlot = CyMap().plot(iData2, iData3)
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_Unit.doHorseDown(pUnit)
				# Horse up
				elif iData1 == 667:
						pPlot = CyMap().plot(iData2, iData3)
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_Unit.doHorseUp(pPlot, pUnit)
				# Emigrant
				elif iData1 == 672:
						pPlot = CyMap().plot(iData2, iData3)
						pCity = pPlot.getPlotCity()
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_City.doEmigrant(pCity, pUnit)
				# Disband city
				elif iData1 == 673:
						pPlot = CyMap().plot(iData2, iData3)
						pCity = pPlot.getPlotCity()
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_City.doDisbandCity(pCity, pUnit, pPlayer)
						PAE_Unit.doGoToNextUnit(pUnit)
				# Hunnen
				elif iData1 == 674:
						# iData2 = iPlayer , iData3 = unitID
						gc.getPlayer(iData2).changeGold(-100)
						pUnit = gc.getPlayer(gc.getBARBARIAN_PLAYER()).getUnit(iData3)
						#pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit.kill(True, -1)
						pUnit = None
						CyInterface().addMessage(iData2, True, 10, CyTranslator().getText("TXT_KEY_POPUP_HUNS_PAID", ()), None, 2, None, ColorTypes(14), 0, 0, False, False)
				# City Revolten
				elif iData1 == 675:
						# iData2 = iPlayer, iData3 = City ID, iData4 = Loyalitaet, iData5 = Button
						# PAE 7.24 Freikaufen aus dem Loyalitaets-Aufstand, Button 0 doppelt, 1 einfach, 2 nichts
						pCity = gc.getPlayer(iData2).getCity(iData3)
						if pCity is not None and not pCity.isNone():
								PAE_City.doRevoltPayment(pCity, iData5, iData4)

				# 676 vergeben (Tech - Unit)

				# 677 Goldkarren / Beutegold / Treasure zw 10 und 40
				elif iData1 == 677:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						if iData2 == 1:
								iGold = 10 + CvUtil.myRandom(30, "677")
								pPlayer.changeGold(iGold)
								CyInterface().addMessage(iData4, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_GOLDKARREN_ADD_GOLD", (iGold,)), "AS2D_BUILD_BANK", 2, None, ColorTypes(8), 0, 0, False, False)
								#pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
								pUnit.kill(True, -1)
								pUnit = None
						elif iData2 == 2:
								PAE_Unit.move2GovCenter(pUnit)
						# ***TEST***
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Beutegold eingesackt (Zeile 444)",150)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Provinzhauptstadt Statthalter Tribut
				elif iData1 == 678:
						PAE_City.onModNetMessage(argsList)

				elif iData1 in [668, 669, 670, 679, 680, 681, 692, 693, 696, 755]:
						if iData4 == gc.getGame().getActivePlayer():
								CyAudioGame().Play2DSound("AS2D_WELOVEKING")
						PAE_Sklaven.onModNetMessage(iData1, iData2, iData3, iData4, iData5)


				elif iData1 == 671 or (iData1 >= 682 and iData1 <= 691):
						PAE_Vassal.onModNetMessage(iData1, iData2, iData3, iData4, iData5)

				# Sklave wird verkauft (am Sklavenmarkt)
				elif iData1 == 694:
						PAE_Sklaven.doSell(iData2, iData3)

				# Unit wird verkauft (beim Soeldnerposten) - Sell unit
				elif iData1 == 695:
						# Confirmation?
						# 695, 0, 0, iOwner, iUnitID
						if iData2 == 0:
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_CONFIRM_SELL_UNIT", ("",)))
								popupInfo.setData1(iData4)
								popupInfo.setData2(iData5)
								popupInfo.setOnClickedPythonCallback("popupSellUnit")  # EntryPoints/CvScreenInterface und CvGameUtils / 695
								if CvUtil.myRandom(2, "695_yes_button") == 0:
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_YES2", ("",)), "")
								else:
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_YES3", ("",)), "")
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_NO2", ("",)), "")
								popupInfo.addPopup(iData4)
						# Confirmed
						# 695, 1, 0, iOwner, iUnitID
						else:
								if iData4 == gc.getGame().getActivePlayer():
										CyAudioGame().Play2DSound("AS2D_COINS")
								pPlayer = gc.getPlayer(iData4)
								pUnit = pPlayer.getUnit(iData5)
								iCost = PyInfo.UnitInfo(pUnit.getUnitType()).getProductionCost() / 2
								if iCost < 1:
										iCost = 80
								if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_MERCENARY")):
										iCost = iCost / 2
								iGold = CvUtil.myRandom(iCost, "695_confirmed") + 5

								SpecialPromosArray = [
										gc.getInfoTypeForString("PROMOTION_WILDLIFE"),
										gc.getInfoTypeForString("PROMOTION_LOYALITAT"),
										gc.getInfoTypeForString("PROMOTION_MERCENARY"),
										gc.getInfoTypeForString("PROMOTION_ANGST")
								]

								# +3 Gold pro Promotion
								iRange = gc.getNumPromotionInfos()
								for j in range(iRange):
										if "_FORM_" in gc.getPromotionInfo(j).getType():
												continue
										if "_RANG_" in gc.getPromotionInfo(j).getType():
												continue
										if "_MORAL_" in gc.getPromotionInfo(j).getType():
												continue
										if "_TRAIT_" in gc.getPromotionInfo(j).getType():
												continue
										if pUnit.isHasPromotion(j) and j not in SpecialPromosArray:
												iGold += 3

								pPlayer.changeGold(iGold)
								gc.getPlayer(gc.getBARBARIAN_PLAYER()).changeGold(iGold)
								if pPlayer.isHuman():
										CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_BUTTON_SELL_UNIT_SOLD", (iGold,)), None, 2, None, ColorTypes(8), 0, 0, False, False)
								pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
								pUnit = None

				# Trojanisches Pferd
				elif iData1 == 697:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						iX = iData2
						iY = iData3
						iRange = 1
						# PAE 7.19.1: nur eine Stadt (staerkste Verteidigung), die Einheit wird dabei verbraucht
						pTarget = None
						iBestDamage = 0
						for x in range(-iRange, iRange+1):
								for y in range(-iRange, iRange+1):
										loopPlot = plotXY(iX, iY, x, y)
										if loopPlot is not None and not loopPlot.isNone():
												if loopPlot.isCity():
														pCity = loopPlot.getPlotCity()
														if pCity.getOwner() != pUnit.getOwner():
																if gc.getTeam(pPlayer.getTeam()).isAtWar(gc.getPlayer(pCity.getOwner()).getTeam()):
																		iDamage = pCity.getDefenseModifier(0)
																		if iDamage > iBestDamage:
																				iBestDamage = iDamage
																				pTarget = pCity
						if pTarget is not None:
								PAE_Unit.doTrojanHorse(pTarget, pUnit)

				# 698 reine INFO für RangPromoUp (Grüne-Pfeil-Beförderung)
				# Ausführung für RangPromoUp in 751
				elif iData1 == 698:
						# PAE 7.19.2: iData2 = Grund (PAE_Unit.getPromoInfoReason): 3 = Tech, 1 = Pferde, 2 = Gold, sonst Hauptstadt/Provinz; iData3 = Zieleinheit
						if iData2 == 3 and iData3 > -1:
								sText = CyTranslator().getText("TXT_KEY_MESSAGE_RANK_TECH_INFO", (gc.getTechInfo(gc.getUnitInfo(iData3).getPrereqAndTech()).getDescription(),))
						elif iData2 == 1:
								sText = CyTranslator().getText("TXT_KEY_MESSAGE_RANK_BONUS_INFO", ("",))
						elif iData2 == 2:
								sText = CyTranslator().getText("TXT_KEY_IMPROVEMENT_REQUIRES_GOLD", ())
						else:
								sText = CyTranslator().getText("TXT_KEY_BUTTON_RANG_PROMO_UP3", ())
						CyInterface().addMessage(iData4, True, 10, sText, None, 2, None, ColorTypes(13), 0, 0, False, False)

				# Unit bekommt Edle Ruestung
				elif iData1 == 699:
						#pPlot = CyMap().plot(iData2, iData3)
						#pCity = pPlot.getPlotCity()
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						iCost = gc.getUnitInfo(pUnit.getUnitType()).getCombat() * 12
						if iCost < 0:
								iCost *= (-1)
						pPlayer.changeGold(-iCost)
						iPromo = gc.getInfoTypeForString("PROMOTION_EDLE_RUESTUNG")
						pUnit.setHasPromotion(iPromo, True)
						pUnit.finishMoves()
						PAE_Unit.doGoToNextUnit(pUnit)

				# Pillage Road
				elif iData1 == 700:
						pPlot = CyMap().plot(iData2, iData3)
						pPlot.setRouteType(RouteTypes.NO_ROUTE)
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pUnit.getGroup().setActivityType(-1)  # to reload the map!
						pUnit.finishMoves()
						PAE_Unit.doGoToNextUnit(pUnit)

				# Unit bekommt Wellen-Oil
				elif iData1 == 701:
						#pPlot = CyMap().plot(iData2, iData3)
						#pCity = pPlot.getPlotCity()
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						iCost = int(PyInfo.UnitInfo(pUnit.getUnitType()).getProductionCost() / 2)
						if iCost <= 0:
								iCost = 80
						pPlayer.changeGold(-iCost)
						iPromo = gc.getInfoTypeForString("PROMOTION_OIL_ON_WATER")
						pUnit.setHasPromotion(iPromo, True)
						pUnit.finishMoves()
						PAE_Unit.doGoToNextUnit(pUnit)

# Vasallen Technologie +++++++++++++++++++++++++

				# Vassal Tech
				elif iData1 == 702:
						PAE_Vassal.do702(iData2, iData3, iData4, iData5)
						# 702 , iHegemon (HI) , iVassal, iTech , iTechCost
						# Yes  : iTech und iTechCost = -1 (+1 Beziehung)
						# Money: iTech und iTechCost
						# NO:  : iTech = -1

				# Vassal Tech (HI-HI)
				elif iData1 == 703:
						# 703 , iHegemon (HI) , iVassal (HI), iTech , iTechCost
						# Yes  : iTech und iTechCost
						# NO:  : iTechCost = -1
						PAE_Vassal.do703(iData2, iData3, iData4, iData5)

				# Religionsaustreibung
				elif iData1 == 704:
						# 704, iPlayer, iCity, iButton, iUnit
						PAE_City.doInquisitorPersecution2(iData2, iData3, iData4, -1, iData5)

				# Veteran -> Eliteunit, Bsp: Principes + Hastati Combat4 -> Triarii mit Combat3 - Belobigung
				elif iData1 == 705:
						# iData1,... 705, 0, iNewUnit, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						# PAE 7.19.2: Zieleinheit und Ort pruefen (gleiche Bedingungen wie der Button)
						if PAE_Unit.canUpgradeVeteran(pUnit, iData3):
								PAE_Unit.doUpgradeVeteran(pUnit, iData3, True)

				# Renegade City (Keep or raze) TASK_RAZE / TASK_DISBAND
				elif iData1 == 706:
						# 706 , iWinner , iCityID, iLoser , keep(0) | enslave(1) | raze(2)
						pPlayer = gc.getPlayer(iData2)
						pCity = pPlayer.getCity(iData3)  # <= gibt None!! checken !
						if iData5 == 1:
								if not pCity.isNone():
										# --- Getting goldkarren / treasure / Beutegold and slaves / Sklaven ------
										# 7.23 Beute = verlorene POP, gleiche Regel wie im Popup
										iNewPop, iNum, iRaze = PAE_City.getRenegadeLoot(pCity.getPopulation())
										for _ in range(iNum):
												CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GOLDKARREN"), pCity.plot(), pPlayer)
												CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_SLAVE"), pCity.plot(), pPlayer)
										pCity.setPopulation(iNewPop)

										# set city and temple slaves => 0
										PAE_Sklaven.doEnslaveCity(pCity)

						elif iData5 == 2 and PAE_City.isRenegadeRazeAllowed(pCity):
								if not pCity.isNone():
										# 7.23 ganze POP als Sklaven, Beutegold wie beim Versklaven, gleiche Regel wie im Popup
										PAE_City.doRazeRenegadeCity(pCity, pPlayer)

				# Hire or Commission Mercenary Menu
				elif iData1 >= 707 and iData1 <= 717:
						PAE_Mercenaries.onModNetMessage(argsList)

				# Unit FORMATIONS ----------------------
				elif iData1 == 718:
						# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("718 erreicht",)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						# iData1,... iFormation, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						if iData3 == gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS") or iData3 == gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS2"):
								pUnit.getGroup().pushMission(MissionTypes.MISSION_FORTIFY, 0, 0, 0, False, True, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
						if iData4 == gc.getGame().getActivePlayer():
								CyAudioGame().Play2DSound("AS2D_COMBAT_UNIT")
						PAE_Unit.doUnitFormation(pUnit, iData3)

				# Promotion Trainer Building (Forest 1, Hills1, ...)
				elif iData1 == 719:
						# 719, iCityID, iBuilding, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData2)
						pUnit = pPlayer.getUnit(iData5)

						pCity.setNumRealBuilding(iData3, 1)
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

				# Legendary unit can become a Great General (Feldherr)
				elif iData1 == 720:
						# 720, 0, 0, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pNewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GREAT_GENERAL"), pUnit.plot(), pPlayer)
						GG_Name = PAE_Unit.getGGName(pPlayer)
						if GG_Name != "":
								pNewUnit.setName(GG_Name)
						PAE_Unit.doRetireVeteran(pUnit)

				# Stall: Elefant, Kamel, Pferd, Esel
				elif iData1 == 721:
						# 721, iCityID, eBonus, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						if pUnit is None or pUnit.isNone() or iData3 == -1:
								return
						# PAE 7.24 aus der Stadt auf ein freies Feld im Stadtradius
						pTargetPlot = pUnit.plot()
						if iData2 != -1 and pTargetPlot.isCity():
								pTargetPlot = PAE_Cultivation.getCityCultivationPlot(pTargetPlot.getPlotCity(), iData3)
						if pTargetPlot is None or not PAE_Cultivation.doCultivateBonus(pTargetPlot, pUnit, iData3, False):
								return
						"""
						if iData3 == 1:
								pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE"), 1)
								self.onBuildingBuilt([pCity, gc.getInfoTypeForString("BUILDING_ELEPHANT_STABLE")])
						elif iData3 == 2:
								pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CAMEL_STABLE"), 1)
								self.onBuildingBuilt([pCity, gc.getInfoTypeForString("BUILDING_CAMEL_STABLE")])
						elif iData3 == 3:
								pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_STABLE"), 1)
								self.onBuildingBuilt([pCity, gc.getInfoTypeForString("BUILDING_STABLE")])
						"""
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

				# Piraten-Feature
				elif iData1 == 722:
						# iData2 = 1: Pirat -> normal
						# iData2 = 2: Normal -> Pirat
						# 722, iData2, 0, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)

						iX = pUnit.getX()
						iY = pUnit.getY()
						bSwitch = True
						iVisible = pUnit.visibilityRange()
						for i in range(-iVisible, iVisible+1):
								for j in range(-iVisible, iVisible+1):
										loopPlot = plotXY(iX, iY, i, j)
										if loopPlot is not None and not loopPlot.isNone():
												iNumUnits = loopPlot.getNumUnits()
												if iNumUnits > 0:
														for k in range(iNumUnits):
																if iData4 != loopPlot.getUnit(k).getOwner() and loopPlot.getUnit(k).getOwner() != gc.getBARBARIAN_PLAYER():
																		bSwitch = False
																		break
										if not bSwitch:
												break
								if not bSwitch:
										break

						if bSwitch:
								lShips = {
										gc.getInfoTypeForString("UNIT_KONTERE"): gc.getInfoTypeForString("UNIT_PIRAT_KONTERE"),
										gc.getInfoTypeForString("UNIT_BIREME"): gc.getInfoTypeForString("UNIT_PIRAT_BIREME"),
										gc.getInfoTypeForString("UNIT_TRIREME"): gc.getInfoTypeForString("UNIT_PIRAT_TRIREME"),
										gc.getInfoTypeForString("UNIT_LIBURNE"): gc.getInfoTypeForString("UNIT_PIRAT_LIBURNE"),
										gc.getInfoTypeForString("UNIT_PIRAT_KONTERE"): gc.getInfoTypeForString("UNIT_KONTERE"),
										gc.getInfoTypeForString("UNIT_PIRAT_BIREME"): gc.getInfoTypeForString("UNIT_BIREME"),
										gc.getInfoTypeForString("UNIT_PIRAT_TRIREME"): gc.getInfoTypeForString("UNIT_TRIREME"),
										gc.getInfoTypeForString("UNIT_PIRAT_LIBURNE"): gc.getInfoTypeForString("UNIT_LIBURNE")
								}
								# Unload units: geht net weil darin canUnload geprueft wird
								#pUnit.doCommand(CommandTypes.COMMAND_UNLOAD_ALL, -1, -1 )
								PAE_Unit.convert(pUnit, lShips[pUnit.getUnitType()], pPlayer)

						else:
								CyInterface().addMessage(iData4, True, 10, CyTranslator().getText("TXT_KEY_HELP_GO2PIRATE3", ("",)), None, 2,
									"Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(11), loopPlot.getX(), loopPlot.getY(), True, True)

				# iData1 723: EspionageMission Info im TechChooser

				# Veteran -> Reservist
				elif iData1 == 724:
						# 724, iCityID, 0, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData2)
						pUnit = pPlayer.getUnit(iData5)

						# PAE 7.24: gleiche Bedingungen wie der Button
						if PAE_Unit.canBecomeReservist(pUnit, pCity):
								pCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"), 1)  # SPECIALIST_RESERVIST
								pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

				# Reservist -> Veteran
				elif iData1 == 725:
						# iData1, iData2, ... iData5
						# First:  725, iCityID, iPlayer, -1, 0
						# Second: 725, iCityID, iPlayer, iButtonID (Typ), 0
						pPlayer = gc.getPlayer(iData3)
						pCity = pPlayer.getCity(iData2)
						iTeam = pPlayer.getTeam()
						pTeam = gc.getTeam(iTeam)
						iCiv = pPlayer.getCivilizationType()

						iReservists = pCity.getFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"))  # SPECIALIST_RESERVIST

						# Units
						bUnit1 = True
						# bUnit2 = True
						bUnit3 = True
						bUnit4 = True
						# bUnit5 = True
						eCiv = gc.getCivilizationInfo(iCiv)

						# Unit 1
						iUnit1 = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_SCHILDTRAEGER"))
						if iUnit1 == -1:
								iUnit1 = gc.getInfoTypeForString("UNIT_SCHILDTRAEGER")
						if not pCity.canTrain(iUnit1, 0, 0):
								bUnit1 = False
						# Unit 1 -> Special Unit: Evocat, Kleruch, Soldurio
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
										iUnit1 = iUnitX
										bUnit1 = True

						# Unit 2
						iUnit2 = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_REFLEX_ARCHER"))
						if iUnit2 == -1:
								iUnit2 = gc.getInfoTypeForString("UNIT_REFLEX_ARCHER")
						if not pCity.canTrain(iUnit2, 0, 0):
								# bUnit2 = False
								iUnit2 = gc.getInfoTypeForString("UNIT_ARCHER")
						# Unit 3
						iUnit3 = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AUXILIAR"))
						if iUnit3 == -1:
								iUnit3 = gc.getInfoTypeForString("UNIT_AUXILIAR")
						if not pTeam.isHasTech(gc.getUnitInfo(iUnit3).getPrereqAndTech()):
								bUnit3 = False
						# Unit 4
						iUnit4 = gc.getInfoTypeForString("UNIT_AUXILIAR_HORSE")
						if not (pTeam.isHasTech(gc.getUnitInfo(iUnit4).getPrereqAndTech()) and pCity.hasBonus(gc.getInfoTypeForString("BONUS_HORSE"))):
								bUnit4 = False

						# Reservist aufstellen
						if iData4 != -1:
								iUnit = -1
								if iData4 == 0 and bUnit1:
										iUnit = iUnit1
								elif iData4 == 1:
										iUnit = iUnit2
								elif iData4 == 2 and bUnit3:
										iUnit = iUnit3
								elif iData4 == 3 and bUnit4:
										iUnit = iUnit4

								if iUnit != -1:
										NewUnit = pPlayer.initUnit(iUnit, pCity.getX(), pCity.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT1"), True)
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT2"), True)
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT3"), True)
										NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT4"), True)

										pCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_RESERVIST"), -1)
										iReservists -= 1
										# NewUnit.finishMoves()
										NewUnit.setImmobileTimer(1)

						# PopUp
						if iReservists > 0:
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_RESERVIST_MAIN", (pCity.getName(), iReservists)))
								popupInfo.setData1(iData2)  # CityID
								popupInfo.setData2(iData3)  # iPlayer
								popupInfo.setOnClickedPythonCallback("popupReservists")

								# Button 0: Schildtraeger
								sz = u""
								if not bUnit1:
										sz += " " + CyTranslator().getText("TXT_KEY_POPUP_NOT_POSSIBLE", ())
								szText = gc.getUnitInfo(iUnit1).getDescriptionForm(0) + sz
								popupInfo.addPythonButton(szText, gc.getUnitInfo(iUnit1).getButton())
								# Button 1: Bogenschuetze
								popupInfo.addPythonButton(gc.getUnitInfo(iUnit2).getDescriptionForm(0), gc.getUnitInfo(iUnit2).getButton())
								# Button 2: Hilfstrupp
								sz = u""
								if not bUnit3:
										sz += " " + CyTranslator().getText("TXT_KEY_POPUP_NOT_POSSIBLE", ())
								szText = gc.getUnitInfo(iUnit3).getDescriptionForm(0) + sz
								popupInfo.addPythonButton(szText, gc.getUnitInfo(iUnit3).getButton())
								# Button 3: Berittener Hilfstrupp
								sz = u""
								if not bUnit4:
										sz += " " + CyTranslator().getText("TXT_KEY_POPUP_NOT_POSSIBLE", ())
								szText = gc.getUnitInfo(iUnit4).getDescriptionForm(0) + sz
								popupInfo.addPythonButton(szText, gc.getUnitInfo(iUnit4).getButton())

								# Cancel button
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
								popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
								popupInfo.addPopup(iData3)


				# Pirate Pillages Villages
				elif iData1 == 726:
						PAE_Unit.onModNetMessage(argsList)


				# iData3 = 1: UNIT_SUPPLY_FOOD Getreidelieferung
				# iData3 = 2: UNIT_SUPPLY_WAGON Getreideaufnahme
				elif iData1 == 727:
						# 727, iCityID, 1 or 2, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData2)
						pUnit = pPlayer.getUnit(iData5)

						if iData3 == 1:
								pCity.changeFood(PAE_Unit.getUnitSupplyFood())
								pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
								pUnit = None
						elif iData3 == 2:
								iStoredCityFood = pCity.getFood()
								iDiff = PAE_Unit.getMaxSupply(pUnit) - PAE_Unit.getSupply(pUnit)
								if iStoredCityFood >= iDiff:
										iFoodChange = iDiff
								else:
										iFoodChange = iStoredCityFood

								pCity.changeFood(-iFoodChange)
								PAE_Unit.fillSupply(pUnit, iFoodChange)
								pUnit.finishMoves()
								PAE_Unit.doGoToNextUnit(pUnit)

				# Karte zeichnen
				if iData1 == 728:
						# 728, iPage/iButtonId, -1, iPlayer, iUnitID
						iPlayer = iData4
						pPlayer = gc.getPlayer(iPlayer)

						# First Page
						if iData2 == -1:
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN", ("", )))
								popupInfo.setOnClickedPythonCallback("popupKartenzeichnungen")
								popupInfo.setData1(iData4)  # iPlayer
								popupInfo.setData2(iData5)  # iUnitID

								# Kosten / Erfolgschance / Trait-Bonus

								# Gebirge: 100 G/30% TRAIT_ORGANIZED oder TRAIT_PROTECTIVE
								txtBonus = ""
								iChance = 30
								iGold = 100
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_ORGANIZED")) or pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_PROTECTIVE")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_1", (iGold, iChance))+txtBonus,
																					",Art/Interface/Buttons/BaseTerrain/Peak.dds,Art/Interface/Buttons/BaseTerrain_TerrainFeatures_Atlas.dds,7,1")

								# Weltwunderstaedte: 200 G/50% TRAIT_CREATIVE oder TRAIT_INDUSTRIOUS
								txtBonus = ""
								iChance = 50
								iGold = 200
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")) or pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_INDUSTRIOUS")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_2", (iGold, iChance))+txtBonus,
																					",Art/Interface/Buttons/Buildings/PoliceStation.dds,Art/Interface/Buttons/Warlords_Atlas_1.dds,1,5")

								# Hafenstaedte: 300 G/50% TRAIT_MARITIME
								txtBonus = ""
								iChance = 50
								iGold = 300
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_MARITIME")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_3", (iGold, iChance))+txtBonus,
																					",Art/Interface/Buttons/Builds/BuildCityRuins.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,3,10")

								# Grosse Handelsstaedte: 400 [ICON_GOLD]/70% (Bonus) TRAIT_FINANCIAL
								txtBonus = ""
								iChance = 70
								iGold = 400
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_FINANCIAL")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_4", (iGold, iChance))+txtBonus, "Art/Interface/Buttons/Buildings/button_city_metropole.dds")

								# Metropolen: 600 G/90% TRAIT_EXPANSIVE
								txtBonus = ""
								iChance = 90
								iGold = 600
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_EXPANSIVE")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_5", (iGold, iChance))+txtBonus, "Art/Interface/Buttons/Buildings/button_city_metropole.dds")

								# Provinzen (ab Pop 10): 800 G/90% TRAIT_IMPERIALIST
								txtBonus = ""
								iChance = 90
								iGold = 800
								if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_IMPERIALIST")):
										iGold = int(iGold * .75)
										txtBonus = " " + CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_TRAITBONUS", ("", ))
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_6", (iGold, iChance))+txtBonus, "Art/Interface/Buttons/Buildings/button_city_provinz.dds")

								# Staedte (ab Pop 6): 1000 G/90%
								txtBonus = ""
								iChance = 90
								iGold = 1000
								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_7", (iGold, iChance))+txtBonus, "Art/Interface/Buttons/Buildings/button_city_stadt.dds")

								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
								popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
								popupInfo.addPopup(iPlayer)

						else:

								bRemoveUnit = False
								iTeam = pPlayer.getTeam()
								MapH = CyMap().getGridHeight()
								MapW = CyMap().getGridWidth()

								# Gebirge: 100 G/30% TRAIT_ORGANIZED oder TRAIT_PROTECTIVE
								if iData2 == 0:
										iChance = 30
										iGold = 100
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_ORGANIZED")) or pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_PROTECTIVE")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												pPlayer.changeGold(-iGold)
												bRemoveUnit = True
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isPeak():
																				bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Weltwunderstaedte: 200 G/50% TRAIT_CREATIVE oder TRAIT_INDUSTRIOUS
								elif iData2 == 1:
										iChance = 50
										iGold = 200
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")) or pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_INDUSTRIOUS")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_2"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.getNumWorldWonders() > 0:
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Hafenstaedte: 300 G/50% TRAIT_MARITIME
								elif iData2 == 2:
										iChance = 50
										iGold = 300
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_MARITIME")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_3"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.isCoastal(5):
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Grosse Handelsstaedte (Traderoutes > 4): 400 [ICON_GOLD]/70% (Bonus) TRAIT_FINANCIAL
								elif iData2 == 3:
										iChance = 70
										iGold = 400
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_FINANCIAL")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_4"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.getTradeRoutes() > 4:
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Metropolen: 600 G/90% TRAIT_EXPANSIVE
								elif iData2 == 4:
										iChance = 90
										iGold = 600
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_EXPANSIVE")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												iBuilding = gc.getInfoTypeForString("BUILDING_METROPOLE")
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_5"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.isHasBuilding(iBuilding):
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Provinzen (ab Pop 10): 800 G/90% TRAIT_IMPERIALIST
								elif iData2 == 5:
										iChance = 90
										iGold = 800
										if pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_IMPERIALIST")):
												iGold = int(iGold * .75)
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_6"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.getPopulation() > 11:
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Staedte (ab Pop 6): 1000 G/90%
								elif iData2 == 6:
										iChance = 90
										iGold = 1000
										if pPlayer.getGold() < iGold:
												CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_MERCENARIES_NOT_ENOUGH_MONEY", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)
										else:
												bRemoveUnit = True
												pPlayer.changeGold(-iGold)
												if iPlayer == gc.getGame().getActivePlayer():
														CyAudioGame().Play2DSound("AS2D_COINS")
												if iChance >= CvUtil.myRandom(100, "728_7"):
														for i in range(MapW):
																for j in range(MapH):
																		pPlot = CyMap().plot(i, j)
																		bShow = False
																		if pPlot.isCity():
																				pCity = pPlot.getPlotCity()
																				if pCity.getPopulation() > 5:
																						bShow = True
																		# Show plot
																		if bShow:
																				pPlot.setRevealed(iTeam, 1, 0, -1)
												else:
														CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_POPUP_KARTE_ZEICHNEN_FAILED", ("",)), None, 2, None, ColorTypes(7), 0, 0, False, False)

								# Scout entfernen
								if bRemoveUnit:
										pUnit = pPlayer.getUnit(iData5)
										pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
										pUnit = None

				# Sklaven -> Bibliothek / Library
				elif iData1 == 729:
						pPlot = CyMap().plot(iData2, iData3)
						pCity = pPlot.getPlotCity()
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_Sklaven.doSlave2Library(pCity, pUnit)

				# PAE 7.24 Sklaven -> Palastbibliothek: 795, iX, iY, iPlayer, iUnitID
				elif iData1 == 795:
						pCity = CyMap().plot(iData2, iData3).getPlotCity()
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						if pUnit is not None and not pUnit.isNone() and pCity is not None and not pCity.isNone():
								PAE_Sklaven.doSlave2PalaceLibrary(pCity, pUnit)

				# Release slaves
				elif iData1 == 730:
						# 730, iCityID, 0, iPlayer, -1/iButton
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData2)
						PAE_Sklaven.doReleaseSlaves(pPlayer, pCity, iData5)

				# Spread religion with a missionary
				elif iData1 == 731:
						# 731, -1, -1, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						iReligion = -1

						# Religion herausfinden
						# pUnit.canSpread (PLOT, iReligion, bool) => geht leider nur in Zusammenhang mit einem PLOT!
						# also wenn die Einheit schon in der Stadt steht, die aber erst gesucht werden muss!
						# Flunky: was ist hiermit?
						# for iReligion in range(gc.getNumReligionInfos()):
						# if gc.getUnitInfo(pUnit.getUnitType()).getReligionSpreads(iReligion): break

						if pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_CELTIC_MISSIONARY"):
								iReligion = 0
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_NORDIC_MISSIONARY"):
								iReligion = 1
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_PHOEN_MISSIONARY"):
								iReligion = 2
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_EGYPT_MISSIONARY"):
								iReligion = 3
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ROME_MISSIONARY"):
								iReligion = 4
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ZORO_MISSIONARY"):
								iReligion = 5
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_GREEK_MISSIONARY"):
								iReligion = 6
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SUMER_MISSIONARY"):
								iReligion = 7
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_HINDU_MISSIONARY"):
								iReligion = 8
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_BUDDHIST_MISSIONARY"):
								iReligion = 9
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_JEWISH_MISSIONARY"):
								iReligion = 10
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_CHRISTIAN_MISSIONARY"):
								iReligion = 11
						elif pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ISLAMIC_MISSIONARY"):
								iReligion = 12

						if iReligion != -1:
								bCanSpread = False
								for pCity in CvUtil.getCities(pPlayer):
										if not pCity.isNone():
												if not pCity.isHasReligion(iReligion):
														pUnit.getGroup().pushMoveToMission(pCity.getX(), pCity.getY())
														pUnit.getGroup().pushMission(MissionTypes.MISSION_SPREAD, iReligion, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)
														bCanSpread = True
														break

								if not bCanSpread:
										CyInterface().addMessage(iData4, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_SPREAD_RELIGION_NEG", (gc.getReligionInfo(iReligion).getDescription(), "")), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Build Limes PopUp
				elif iData1 == 733:
						# 733, -1 oder iButtonID, -1, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)

						lBuildInfos = [
								gc.getInfoTypeForString("BUILD_LIMES1"),
								gc.getInfoTypeForString("BUILD_LIMES2"),
								gc.getInfoTypeForString("BUILD_LIMES3"),
								gc.getInfoTypeForString("BUILD_LIMES4"),
								gc.getInfoTypeForString("BUILD_LIMES5"),
								gc.getInfoTypeForString("BUILD_LIMES6"),
								gc.getInfoTypeForString("BUILD_LIMES7"),
								gc.getInfoTypeForString("BUILD_LIMES8"),
								gc.getInfoTypeForString("BUILD_LIMES9"),
						]
						lImpInfos = [
								gc.getInfoTypeForString("IMPROVEMENT_LIMES1"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES2"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES3"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES4"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES5"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES6"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES7"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES8"),
								gc.getInfoTypeForString("IMPROVEMENT_LIMES9")
						]
						if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_DEFENCES_2")):
								lBuildInfos.extend([
										gc.getInfoTypeForString("BUILD_LIMES2_1"),
										gc.getInfoTypeForString("BUILD_LIMES2_2"),
										gc.getInfoTypeForString("BUILD_LIMES2_3"),
										gc.getInfoTypeForString("BUILD_LIMES2_4"),
										gc.getInfoTypeForString("BUILD_LIMES2_5"),
										gc.getInfoTypeForString("BUILD_LIMES2_6"),
										gc.getInfoTypeForString("BUILD_LIMES2_7"),
										gc.getInfoTypeForString("BUILD_LIMES2_8"),
										gc.getInfoTypeForString("BUILD_LIMES2_9")
								])
								lImpInfos.extend([
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_1"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_2"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_3"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_4"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_5"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_6"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_7"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_8"),
										gc.getInfoTypeForString("IMPROVEMENT_LIMES2_9")
								])

						# PopUp
						if iData2 == -1:

								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
								popupInfo.setOnClickedPythonCallback("popupBuildLimes")
								popupInfo.setData1(iData4)  # iPlayer
								popupInfo.setData2(iData5)  # iUnitID
								popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_BUILDLIMES_1", ("", )))

								j = 0
								for i in lBuildInfos:
										pBuildInfo = gc.getBuildInfo(i)
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_BUILDLIMES_2", (pBuildInfo.getDescription(), pBuildInfo.getCost(),
																							gc.getImprovementInfo(lImpInfos[j]).getDefenseModifier())), pBuildInfo.getButton())
										j += 1

								popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_CANCEL", ("", )), "Art/Interface/Buttons/Actions/Cancel.dds")
								popupInfo.setFlags(popupInfo.getNumPythonButtons()-1)
								popupInfo.addPopup(iData4)

						# Build improvement
						else:
								pBuildInfo = gc.getBuildInfo(lBuildInfos[iData2])
								if pPlayer.getGold() >= pBuildInfo.getCost():
										pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS"), False)
										pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS2"), False)
										pUnit.getGroup().popMission()
										pUnit.getGroup().pushMission(MissionTypes.MISSION_BUILD, lBuildInfos[iData2], 0, 0, False, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)

				# Sklaven zu Feldsklaven oder Bergwerksklaven (HI only)
				elif iData1 == 734:
						# 734, iCityID, Typ: 1=Feld 2=Bergwerk, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pCity = pPlayer.getCity(iData2)
						# Feldsklaven
						if iData3 == 1:
								pCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_FOOD"), 1)
						# Bergwerksklave
						else:
								pCity.changeFreeSpecialistCount(gc.getInfoTypeForString("SPECIALIST_SLAVE_PROD"), 1)
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

				# Salae oder Dezimierung
				elif iData1 == 735:
						# 735, Typ: 1=Sold 2=Dezimierung, 0=PopUp oder 1=Anwenden,  iPlayer, iUnitID
						iPlayer = iData4
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)

						# Sold
						if iData2 == 1:
								# +x Gold pro Promotion
								FormationArray = [
										gc.getInfoTypeForString("PROMOTION_WILDLIFE"),
										gc.getInfoTypeForString("PROMOTION_LOYALITAT"),
										gc.getInfoTypeForString("PROMOTION_MERCENARY")
								]
								iGold = pUnit.baseCombatStr() * 3
								iRange = gc.getNumPromotionInfos()
								for j in range(iRange):
										if "_FORM_" in gc.getPromotionInfo(j).getType():
												continue
										if "_RANG_" in gc.getPromotionInfo(j).getType():
												continue
										if "_MORAL_" in gc.getPromotionInfo(j).getType():
												continue
										if "_TRAIT_" in gc.getPromotionInfo(j).getType():
												continue
										if pUnit.isHasPromotion(j) and j not in FormationArray:
												iGold += 3

								iGoldSalz = iGold - iGold / 4

								if pPlayer.hasBonus(gc.getInfoTypeForString("BONUS_SALT")):
										iGold = iGoldSalz

								# PopUp Beschreibung und Auswahl
								if iData3 == 0:
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
										popupInfo.setText(CyTranslator().getText("TXT_KEY_ACTION_SALAE_2", (iGold, iGoldSalz)))
										popupInfo.setData1(iData4)
										popupInfo.setData2(iData5)
										popupInfo.setData3(1)
										popupInfo.setOnClickedPythonCallback("popupActionSalaeDecimatio")  # EntryPoints/CvScreenInterface und CvGameUtils / 735
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_SALAE_YES", ("",)), "")
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_SALAE_NO", ("",)), "")
										popupInfo.addPopup(iData4)

								# Anwenden
								else:
										pPlayer.changeGold(-iGold)

										# Erfolgreich 4:5
										if CvUtil.myRandom(5, "735 Salae") < 4:
												# Promo herausfinden
												iPromo = gc.getInfoTypeForString("PROMOTION_MERCENARY")
												if not pUnit.isHasPromotion(iPromo):
														iPromo = gc.getInfoTypeForString("PROMOTION_MORAL_NEG5")
														if not pUnit.isHasPromotion(iPromo):
																iPromo = gc.getInfoTypeForString("PROMOTION_MORAL_NEG4")
																if not pUnit.isHasPromotion(iPromo):
																		iPromo = gc.getInfoTypeForString("PROMOTION_MORAL_NEG3")
																		if not pUnit.isHasPromotion(iPromo):
																				iPromo = gc.getInfoTypeForString("PROMOTION_MORAL_NEG2")
																				if not pUnit.isHasPromotion(iPromo):
																						iPromo = gc.getInfoTypeForString("PROMOTION_MORAL_NEG1")
												pUnit.setHasPromotion(iPromo, False)
												CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_SALAE_POS", (gc.getPromotionInfo(iPromo).getDescription(),)), None,
													InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Actions/button_action_salae.dds", ColorTypes(8), pUnit.getX(), pUnit.getY(), True, True)

										# Keine Auswirkung
										else:
												CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_SALAE_NEG", ("",)), None, InterfaceMessageTypes.MESSAGE_TYPE_INFO,
													"Art/Interface/Buttons/Actions/button_action_salae.dds", ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)

										pUnit.finishMoves()
										PAE_Unit.doGoToNextUnit(pUnit)

						# Dezimierung
						elif iData2 == 2:
								# PopUp Beschreibung und Auswahl
								if iData3 == 0:
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
										popupInfo.setText(CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_2", ("",)))
										popupInfo.setData1(iData4)
										popupInfo.setData2(iData5)
										popupInfo.setData3(2)
										popupInfo.setOnClickedPythonCallback("popupActionSalaeDecimatio")  # EntryPoints/CvScreenInterface und CvGameUtils / 735
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_YES", ("",)), "")
										popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_NO", ("",)), "")
										popupInfo.addPopup(iData4)

								# Anwenden
								else:

										iRand = CvUtil.myRandom(10, "Dezimierung")

										if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_MERCENARY")):
												iChance = 2  # entspricht 20%
										else:
												iChance = 0

										# Einheit wird barbarisch
										if iRand < iChance:

												# Einen guenstigen Plot suchen
												rebelPlotArray = []
												reservePlotArray = []
												iRange = 1
												iX = pUnit.getX()
												iY = pUnit.getY()
												for i in range(-iRange, iRange+1):
														for j in range(-iRange, iRange+1):
																loopPlot = plotXY(iX, iY, i, j)
																if loopPlot is not None and not loopPlot.isNone() and not loopPlot.isUnit():
																		if loopPlot.isHills() and loopPlot.getOwner() == iPlayer:
																				rebelPlotArray.append(loopPlot)
																		if loopPlot.getOwner() == iPlayer and not (loopPlot.isWater() or loopPlot.isImpassable() or loopPlot.isCity()):
																				reservePlotArray.append(loopPlot)

												if not rebelPlotArray:
														rebelPlotArray = reservePlotArray

												if rebelPlotArray:
														iPlot = CvUtil.myRandom(len(rebelPlotArray), "rebelPlotArray")
														pPlot = rebelPlotArray[iPlot]
														NewUnit = gc.getPlayer(gc.getBARBARIAN_PLAYER()).initUnit(pUnit.getUnitType(), pPlot.getX(), pPlot.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)

														iRange = gc.getNumPromotionInfos()
														for j in range(iRange):
																if pUnit.isHasPromotion(j):
																		NewUnit.setHasPromotion(j, True)

														NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MORAL_NEG5"), False)
														NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MORAL_NEG4"), False)
														NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MORAL_NEG3"), False)
														NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MORAL_NEG2"), False)
														NewUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MORAL_NEG1"), False)

														CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_BARBAR", ("",)), None, InterfaceMessageTypes.MESSAGE_TYPE_INFO,
																"Art/Interface/Buttons/Actions/button_action_dezimierung.dds", ColorTypes(7), NewUnit.getX(), NewUnit.getY(), True, True)
														pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
														pUnit = None
												else:
														CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_OUT", ("",)), None, InterfaceMessageTypes.MESSAGE_TYPE_INFO,
																"Art/Interface/Buttons/Actions/button_action_dezimierung.dds", ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
														pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
														pUnit = None

										# Decimatio ist erfolgreich
										elif iRand < iChance+5:
												# Unit verletzen
												pUnit.changeDamage(10, False)

												lBadPromo = [
														gc.getInfoTypeForString("PROMOTION_MERCENARY"),
														gc.getInfoTypeForString("PROMOTION_MORAL_NEG5"),
														gc.getInfoTypeForString("PROMOTION_MORAL_NEG4"),
														gc.getInfoTypeForString("PROMOTION_MORAL_NEG3"),
														gc.getInfoTypeForString("PROMOTION_MORAL_NEG2"),
														gc.getInfoTypeForString("PROMOTION_MORAL_NEG1")
												]

												lGoodPromo = [
														gc.getInfoTypeForString("PROMOTION_COMBAT6"),
														gc.getInfoTypeForString("PROMOTION_COMBAT5"),
														gc.getInfoTypeForString("PROMOTION_COMBAT4"),
														gc.getInfoTypeForString("PROMOTION_COMBAT3")
												]

												# Promo herausfinden (fuer die Meldung merken, iPromo wird unten beim Rang ueberschrieben)
												iLostPromo = lBadPromo[0]
												for iPromo in lBadPromo:
														if pUnit.isHasPromotion(iPromo):
																pUnit.setHasPromotion(iPromo, False)
																iLostPromo = iPromo
																break

												# Rang verlieren
												for iPromo in lGoodPromo:
														if pUnit.isHasPromotion(iPromo):
																pUnit.setHasPromotion(iPromo, False)
																break

												CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_POS", (gc.getPromotionInfo(iLostPromo).getDescription(),)), None,
														InterfaceMessageTypes.MESSAGE_TYPE_INFO, "Art/Interface/Buttons/Actions/button_action_dezimierung.dds", ColorTypes(8), pUnit.getX(), pUnit.getY(), True, True)
												pUnit.finishMoves()
												PAE_Unit.doGoToNextUnit(pUnit)

										# Keine Auswirkung
										else:
												CyInterface().addMessage(iData4, True, 8, CyTranslator().getText("TXT_KEY_ACTION_DECIMATIO_NEG", ("",)), None, InterfaceMessageTypes.MESSAGE_TYPE_INFO,
														"Art/Interface/Buttons/Actions/button_action_dezimierung.dds", ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
												pUnit.finishMoves()
												PAE_Unit.doGoToNextUnit(pUnit)

				# Handelsposten errichten
				elif iData1 == 736:
						# 736, 0, 0, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						PAE_Unit.doBuildHandelsposten(pUnit)

				# Statthalter Tribut
				elif iData1 == 737:
						PAE_City.onModNetMessage(argsList)

				# 738-742: Cultivation feature / Bonusverbreitung ( Cultivation / Trade / Boggy )

				# ~ # 738: Create popup for bonus cultivation
				# ~ if iData1 == 738:
						# ~ pPlayer = gc.getPlayer(iData2)
						# ~ pUnit = pPlayer.getUnit(iData3)
						# ~ # iData4 = int von iIsCity
						#~ PAE_Cultivation.doPopupChooseBonusForCultivation(pUnit, iData4)

				# 738, iPlayer, iUnit, iIsCity, iData5 (0 = new cultivation, 1 = replace)
				# Cultivate bonus.
				elif iData1 == 738:
						pPlayer = gc.getPlayer(iData2)
						pUnit = pPlayer.getUnit(iData3)
						eBonus = CvUtil.getScriptData(pUnit, ["b"], -1)
						if eBonus != -1:
								pPlot = pUnit.plot()
								if pPlot.isCity():
										pPlot = PAE_Cultivation.getCityCultivationPlot(pPlot.getPlotCity(), eBonus)
								PAE_Cultivation.doCultivateBonus(pPlot, pUnit, eBonus, iData5==1)

				# Collect bonus from plot
				elif iData1 == 739:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						if iData2 == -1:
								# Kaufen in der Stadt
								if iData3 == 1:
										PAE_Cultivation.doPopupChooseBonus4Cultivation(pUnit)
								# Kaufen vom Plot
								elif iData3 == 2:
										PAE_Cultivation.doPopupChooseBonus4Cultivation(pUnit)
								# Collect (0 und 4), Stehlen (3)
								else:
										iPlotOwner = pUnit.plot().getOwner()
										# Stehlen kostet Spionagepunkte, aber nur wenn das Aufladen geklappt hat
										if PAE_Cultivation.doCollectBonus4Cultivation(pUnit) and iData3 == 3 and iPlotOwner != -1:
												gc.getTeam(pPlayer.getTeam()).changeEspionagePointsAgainstTeam(gc.getPlayer(iPlotOwner).getTeam(), -50)
						# im Popup ausgewaehlt, iData2 = BonusType
						else:
								PAE_Cultivation.doBuyBonus4Cultivation(pUnit, iData2)

				# Create popup for buying bonus (in city)
				elif iData1 == 740:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pCity = CyMap().plot(iData2, iData3).getPlotCity()
						PAE_Trade.doPopupChooseBonus(pUnit, pCity)

				# Sell bonus (in city)
				elif iData1 == 741:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pCity = CyMap().plot(iData2, iData3).getPlotCity()
						PAE_Trade.doSellBonus(pUnit, pCity)
						# PAE_Unit.doGoToNextUnit(pUnit)

				# Buy bonus (in city). Called by CvScreensInterface.
				elif iData1 == 742:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						eBonus = iData2
						iCityOwner = iData3
						PAE_Trade.doBuyBonus(pUnit, eBonus, iCityOwner)

				# popupUsurpatorTribut
				elif iData1 == 743:
						PAE_Unit.onModNetMessage(argsList)

				# 744-748: Automated trade routes
				# Automated trade route: first popup (choose civ 1)
				elif iData1 == 744:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						# Falls Erstellung der Route zwischendurch abgebrochen wird, kann eine halbfertige Route im
						# ScriptData gespeichert sein - daher wird die Route zunaechst auf inaktiv gesetzt und erst
						# am Ende des Vorgangs aktiviert
						CvUtil.addScriptData(pUnit, "autA", 0)
						# Next step: choose civ
						PAE_Trade.doPopupAutomatedTradeRoute(pUnit, 1, -1, -1)

				# Automated trade route: after choosing city 1
				elif iData1 == 745:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						pCity = gc.getPlayer(iData2).getCity(iData3)
						CvUtil.addScriptData(pUnit, "autX1", pCity.getX())
						CvUtil.addScriptData(pUnit, "autY1", pCity.getY())
						# Next step: Choose bonus 1 => civ 2 => city 2 => bonus 2
						PAE_Trade.doPopupAutomatedTradeRoute(pUnit, 3, iData2, iData3)

				# Automated trade route: after choosing city 2
				elif iData1 == 746:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						pCity = gc.getPlayer(iData2).getCity(iData3)
						CvUtil.addScriptData(pUnit, "autX2", pCity.getX())
						CvUtil.addScriptData(pUnit, "autY2", pCity.getY())
						# Next step: Choose bonus 2
						PAE_Trade.doPopupAutomatedTradeRoute(pUnit, 6, iData2, iData3)

				# Automated trade route: after choosing bonus
				elif iData1 == 747:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						eBonus = iData2
						bFirst = iData3
						if bFirst:
								CvUtil.addScriptData(pUnit, "autB1", eBonus)
								# Next step: choose civ 2 => city 2 => bonus 2
								PAE_Trade.doPopupAutomatedTradeRoute(pUnit, 4, -1, -1)
						else:
								# 7.22: -2 = keine Ware, am Ziel aufwachen
								if eBonus == -2:
										eBonus = -1
										CvUtil.addScriptData(pUnit, "autW", 1)
								else:
										CvUtil.removeScriptData(pUnit, "autW")
								CvUtil.addScriptData(pUnit, "autB2", eBonus)
								# Start trade route
								CvUtil.addScriptData(pUnit, "autA", 1)
								PAE_Trade.doAutomateMerchant(pUnit)

				elif iData1 == 748:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						CvUtil.addScriptData(pUnit, "autA", 0)
						PAE_Unit.doGoToNextUnit(pUnit)

				# --------------------------------
				# 749: Allgemeine Infos zu Buttons
				# 750: Unit Ethnic Info
				# --------------------------------

				# 751: Unit Rang Promo / Upgrade to new unit with new additional PAE ranking system
				elif iData1 == 751:
						# iData1, iData2, ... , iData5
						# 751, iNewUnit, -1, iPlayer, iUnitID
						# PAE 7.19.2: iData2 = gewaehlte Zieleinheit (wird in doUpgradeRang geprueft)
						PAE_Unit.doUpgradeRang(iData4, iData5, iData2)

				# 752: bless units
				# iData2 0: Bless units (Hagia Sophia)
				# iData2 1,2: ?
				# iData2 3: Better morale (Zeus)
				elif iData1 == 752:
						# iData1, iData2, ... , iData5
						# 752, 0 or 1, -1, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						if iData2 == 1:
								PAE_Unit.doMoralUnit(pUnit)
								PAE_Unit.doGoToNextUnit(pUnit)
						elif iData2 == 3:
								PAE_Unit.doMoralUnits(pUnit,3)
								PAE_Unit.doGoToNextUnit(pUnit)
						else:
								PAE_Unit.doBlessUnits(pUnit)

				# Slave -> Latifundium oder Village/Dorf
				# Emigrant -> Village/Dorf
				# Emigrant+Settler -> Village->Town (Tech: Heilkunde)
				elif iData1 == 753:
						# 753, 0,1 oder 2, -1, iPlayer, iUnitID
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pPlot = pUnit.plot()
						if iData2 == 1:
								PAE_Sklaven.doUpgradeLatifundium(pPlot)
						elif iData2 == 2:
								pPlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_TOWN"))
						else:
								pPlot.changeUpgradeProgress(10)
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

				# 754: Obsolete text in Tech Screen (Units, Projects)
				# 755: Sklave -> Brotmanufaktur

				# 756: Legion in Ausbildung -> neuer Rang
				elif iData1 == 756:
						# iData1, iData2, ... , iData5
						# 756, -1, -1, iPlayer, iUnitID
						PAE_Unit.doKastell(iData4, iData5)

				# Statthalter ansiedeln
				elif iData1 == 757:
						# 757, -1, iOwner, iUnitID, iCityID
						pPlayer = gc.getPlayer(iData3)
						pUnit = pPlayer.getUnit(iData4)
						pCity = pPlayer.getCity(iData5)
						PAE_Unit.doSettleStatthalter(pUnit, pCity)

				# Collect Heldendenkmal from city
				# iData2: 0: collect, 1: build
				# iData2 = 0, Schritt 2: iData3: iBuilding
				elif iData1 == 758:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						# Collect
						if iData2 == 0:
								if iData3 == -1:
										PAE_Unit.doPopupChooseHeldendenkmal(pUnit)
								else:
										PAE_Unit.doCollectHeldendenkmal(pUnit, iData3)

						# Build
						else:
								PAE_Unit.doSetHeldendenkmal(pUnit)

				# 759: give units morale
				elif iData1 == 759:
						# iData1, iData2, ... , iData5
						# 759, iTyp (1: Rhetorik, 2:Sklavenopfer), -1, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						PAE_Unit.doMoralUnits(pUnit, iData2)
						if iData2 == 2:
								PAE_Unit.doKillSlaveFromPlot(pUnit)
						pUnit.finishMoves()
						# next unit
						PAE_Unit.doGoToNextUnit(pUnit)

				# 760: slaves: head off
				elif iData1 == 760:
						# iData1, iData2, ... , iData5
						# 760, iX, iY, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						PAE_Unit.doMoralUnit(pUnit)
						PAE_Unit.doKillSlaveFromPlot(pUnit)
						pUnit.finishMoves()

				# 761: slave fight to gain XP
				elif iData1 == 761:
						# iData1, iData2, ... , iData5
						# 761, iX, iY, iPlayer, iUnitID
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						PAE_Unit.doGetXPbySlave(pUnit)

				# Buy escort for merchants / Begleitschutz kaufen
				# iData2 = iCost
				elif iData1 == 762:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						PAE_Unit.doBuyEscort(pUnit, iData2)

				# Capture forts / Forts und Handelsposten erobern
				# elif iData1 == 763:
				#    pPlayer = gc.getPlayer(iData4)
				#    pUnit = pPlayer.getUnit(iData5)
				#    CvUtil.addScriptData(pPlot, "p", iData4)
				#    pUnit.plot().setCulture(iData4, 1, True)
				#    pUnit.plot().setOwner(iData4)
				#    pUnit.finishMoves()

				# Vasallenfenster
				elif iData1 == 764:
						PAE_Vassal.onModNetMessage(iData1, iData2, iData3, iData4, iData5)

				# Generals Aktionen
				elif iData1 == 765:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)

						# General: Wald verbrennen / Verbrannte Erde hinterlassen
						if iData2 == 0 or iData2 == 2:
							PAE_Unit.doBurnDownForest(pUnit)
							#PAE_Unit.doGoToNextUnit(pUnit)

						# General: Ramme bauen
						elif iData2 == 1:
							if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_WEHRTECHNIK")):
									iNewUnit = gc.getInfoTypeForString("UNIT_BATTERING_RAM")
							else:
									iNewUnit = gc.getInfoTypeForString("UNIT_RAM")
							pNewUnit = pPlayer.initUnit(iNewUnit, pUnit.getX(), pUnit.getY(), UnitAITypes.UNITAI_UNKNOWN, DirectionTypes.DIRECTION_SOUTH)
							pNewUnit.finishMoves()
							pUnit.finishMoves()
							PAE_Unit.doGoToNextUnit(pUnit)

				# Horse change / Pferdewechsel (Held, General oder bestimmte Einheiten mit sehr hohem Rang)
				elif iData1 == 766:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						if pPlayer.isHuman():
								CyInterface().addMessage(iData4, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_PFERDEWECHSEL_DONE", ()), None, 2, None, ColorTypes(8), 0, 0, False, False)
						# PAE 7.19.1: frisches Reittier -> volle Bewegungspunkte
						pUnit.setMoves(0)
						pUnit.setMadeAttack(True)

				# Magnetkompass
				elif iData1 == 767:
						PAE_Unit.onModNetMessage(argsList)

				# Schiff reparieren / Crew austauschen
				elif iData1 == 768:
						PAE_Unit.onModNetMessage(argsList)

				# Great Prophet Holy City
				elif iData1 == 769:
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData3)
						gc.getGame().setHolyCity(iData2, pCity, 0)
						pUnit = pPlayer.getUnit(iData5)
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None
						for iPlayer in range(gc.getMAX_PLAYERS()):
								if not gc.getPlayer(iPlayer).isNone() and gc.getPlayer(iPlayer).isHuman():
										CyInterface().addMessage(iPlayer, True, 10,
											CyTranslator().getText("TXT_KEY_MESSAGE_GREAT_PROPHET_HOLY_CITY", (pCity.getName(),gc.getReligionInfo(iData2).getDescription())),
											"AS2D_WELOVEKING", 2, "Art/Interface/Buttons/Actions/button_action_holycity.dds", ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

				# sell buildings of a city
				elif iData1 == 770:
						PAE_City.onModNetMessage(argsList)

				# Hunter/Worker: Lager oder Beobachtungsturm bauen
				elif iData1 == 771:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						if iData2 == 1:
								pUnit.plot().setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_CAMP"))
						elif iData2 == 2:
								pUnit.plot().setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_TURM"))
						elif iData2 == 3:
								pUnit.plot().setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_ORE_CAMP"))
								#pUnit.getGroup().pushMission(MissionTypes.MISSION_BUILD, gc.getInfoTypeForString("BUILD_ORE_CAMP"), 0, 0, False, False, MissionAITypes.MISSIONAI_BUILD, pUnit.plot(), pUnit)
						#elif iData2 == 4:
						#		pUnit.plot().setRouteType(gc.getInfoTypeForString("ROUTE_PATH"))
						pPlayer.changeGold(-4)
						pUnit.finishMoves()
						PAE_Unit.doGoToNextUnit(pUnit)

				# Gladiatorenschule bauen
				elif iData1 == 772:
						pPlayer = gc.getPlayer(iData4)
						pCity = pPlayer.getCity(iData3)
						pUnit = pPlayer.getUnit(iData5)

						iBuilding = gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")
						pCity.setNumRealBuilding(iBuilding, 1)
						pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
						pUnit = None

						# Movie, PAE 7.24: Bau-Sound kommt aus CvWonderMovieScreen
						popupInfo = CyPopupInfo()
						popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
						popupInfo.setData1(iBuilding)
						popupInfo.setData2(pCity.getID())
						popupInfo.setData3(0)
						popupInfo.setText(u"showWonderMovie")
						popupInfo.addPopup(iData4)

				# Go2city button
				elif iData1 == 773:
						PAE_Unit.onModNetMessage(argsList)
				# terraforming button (Great prophet)
				elif iData1 == 774:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						if pUnit is not None and not pUnit.isNone():
								PAE_Unit.doTerraforming(pUnit)

				# Katapulte/Catapults
				elif iData1 == 775:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						pPlot = pUnit.plot()
						if iData2 == 1:
								if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_TORSION3")):
										PAE_Unit.changeUnit(pUnit, gc.getInfoTypeForString("UNIT_FIRE_CATAPULT"), False)
						#elif iData2 == 2:
						#		PAE_Unit.changeUnit(pUnit, gc.getInfoTypeForString("UNIT_COW_CATAPULT"), True)
						else:
								iNewUnit = gc.getInfoTypeForString("UNIT_CATAPULT")
								iNewUnitClass = gc.getUnitInfo(iNewUnit).getUnitClassType()
								iNewUnit = gc.getCivilizationInfo(pPlayer.getCivilizationType()).getCivilizationUnits(iNewUnitClass)
								PAE_Unit.changeUnit(pUnit, iNewUnit, False)

				# PAE 7.18.4: Elefanten umwandeln (Mahuts)
				# 776, iNewUnit, -1, iPlayer, iUnitID
				elif iData1 == 776:
						pPlayer = gc.getPlayer(iData4)
						pUnit = pPlayer.getUnit(iData5)
						lElephantClasses = (gc.getInfoTypeForString("UNITCLASS_WORK_ELEPHANT"), gc.getInfoTypeForString("UNITCLASS_WAR_ELEPHANT"))
						if pUnit is not None and not pUnit.isNone() and pUnit.canMove() and gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_ELEFANTENZUCHT")):
								# Ziel: Arbeits- oder Kriegselefant. Ausgang: wilder, Arbeits- oder Kriegselefant, nicht derselbe Typ
								if gc.getUnitInfo(iData2).getUnitClassType() in lElephantClasses and pUnit.getUnitType() != iData2 and \
										(pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ELEFANT") or pUnit.getUnitClassType() in lElephantClasses):
										bOK = True
										# wilder Elefant: nur in eigener Stadt, kostet 50 Gold
										if pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_ELEFANT"):
												if pUnit.plot().isCity() and pUnit.plot().getOwner() == iData4 and pPlayer.getGold() >= 50:
														pPlayer.changeGold(-50)
												else:
														bOK = False
										if bOK:
												pNewUnit = PAE_Unit.doUpgradeVeteran(pUnit, iData2, False)
												if pNewUnit is not None:
														pNewUnit.finishMoves()

				# 7.19.2 Freie Leaderwahl in Szenarien
				# 777, iLeader, -1, iPlayer, -1
				elif iData1 == 777:
						PAE_FreeLeader.doChangeLeader(iData4, iData2)

				# 7.19.2 Wunderruinen Popup
				# 778, iCityID, iWonder, iPlayer, iChoice
				elif iData1 == 778:
						PAE_Disasters.doWonderRuinsChoice(iData4, iData2, iData3, iData5)

				# 7.22 Haendler-Autoroute: 779, iAction, -1, iPlayer, iUnitID
				# iAction 0 = am Ziel aufwachen umschalten, 1 = gespeicherte Route fortsetzen, 2 = zuerst heilen umschalten, 3 = Route loeschen
				elif iData1 == 779:
						pUnit = gc.getPlayer(iData4).getUnit(iData5)
						if pUnit is not None and not pUnit.isNone():
								if iData2 == 0:
										if int(CvUtil.getScriptData(pUnit, ["autW"], 0)):
												CvUtil.removeScriptData(pUnit, "autW")
										else:
												CvUtil.addScriptData(pUnit, "autW", 1)
								elif iData2 == 2:
										if int(CvUtil.getScriptData(pUnit, ["autH"], 0)):
												CvUtil.removeScriptData(pUnit, "autH")
										else:
												CvUtil.addScriptData(pUnit, "autH", 1)
								elif iData2 == 1:
										if CvUtil.getScriptData(pUnit, ["autX1"], -1) != -1 and CvUtil.getScriptData(pUnit, ["autX2"], -1) != -1:
												CvUtil.removeScriptData(pUnit, "autS")
												CvUtil.addScriptData(pUnit, "autA", 1)
												PAE_Trade.doAutomateMerchant(pUnit)
								elif iData2 == 3:
										PAE_Trade.doDeleteTradeRoute(pUnit)

				# ab 780 ist frei, 795 ist Palastbibliothek

# ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++


		def onInit(self, argsList):
				'Called when Civ starts up'
				CvUtil.pyPrint('OnInit')
				# PB Host hat probleme mit verschiedenen Importen
				if not CvUtil.isPBMod():
						if RAMK_WRAP_FUNCTIONS:
								import Wrappers
								Wrappers.addWrappers()

		def onUpdate(self, argsList):
				'Called every frame'
				fDeltaTime = argsList[0]

				# allow camera to be updated
				CvCameraControls.g_CameraControls.onUpdate(fDeltaTime)

				# PAE - River tiles
				#if self.bRiverTiles_NeedUpdate:
				#		self.bRiverTiles_NeedUpdate = False
				#		CvRiverUtil.initRiverTiles(False)
				#		CvRiverUtil.addGoldNearbyRiverTiles()
				# PAE - River tiles end

		def onWindowActivation(self, argsList):
				'Called when the game window activates or deactivates'
				bActive = argsList[0]
				''' Updater ist weiter oben deaktiviert ohne Verbindung mit PB Mod. 
				Das müsste also so zu Fehlern führen
				Es ist gut, dass die Funktionen mit eingebaut sind, aber wird vermutlich nicht genutzt werden.
				# PB Mod - Mod Updater
				if CvUtil.isPBMod() and not hasattr(CvScreensInterface, "showModUpdaterScreen"):
						CvModUpdaterScreen.integrate()

				# Show ModUpdater screen after Window switch
				if CvUtil.isPBMod() and bActive:
						CvScreensInterface.showModUpdaterScreen(True)
				# PB Mod - Mod Updater END
				'''
				return

		def onUnInit(self, argsList):
				'Called when Civ shuts down'
				CvUtil.pyPrint('OnUnInit')
				# Start PB Mod Copy
				if CvUtil.isPBMod() and "__ee_whip_handle" in self.__dict__:
						CyAudioGame().Destroy2DSound(self.__ee_whip_handle)
						del self.__dict__["__ee_whip_handle"]
				# End PB Mod Copy

		def onPreSave(self, argsList):
				"called before a game is actually saved"
				CvUtil.pyPrint('OnPreSave')

		def onSaveGame(self, argsList):
				"return the string to be saved - Must be a string"
				return ""

		def onLoadGame(self, argsList):

				#for iPlayer in range(gc.getMAX_PLAYERS()):
				#	  player = gc.getPlayer(iPlayer)
				#	  if player.isAlive():
				#			CvUtil.pyPrint("=== Civics for Player %d ===" % iPlayer)
				#			for iCivicOption in range(gc.getNumCivicOptionInfos()):
				#				 civicType = player.getCivics(iCivicOption)
				#				 CvUtil.pyPrint("  %s: %s" %
				#						 (gc.getCivicOptionInfo(iCivicOption).getDescription(),
				#						  gc.getCivicInfo(civicType).getDescription()))

				# +++++ PAE Debug: disband/delete things to check CtD reasons)
				#self.onGameStartAndKickSomeAss()

				# force deactivation, otherwise CtD when choosing a religion with forbidden tech require
				gc.getGame().setOption(gc.getInfoTypeForString("GAMEOPTION_PICK_RELIGION"), False)

				# PAE - River tiles
				#self.bRiverTiles_WaitOnMainInterface = True

				# PAE_Lists needs to be initialised
				L.init()
				# PAE_Trade needs to be initialised
				PAE_Trade.init()

				PAE_Christen.init()

				# PAE 7.24 Kopfzeile im KI-Log
				self.logAIGameHeader("geladen")

				# ---------------- Schmelzen 2/4 (BoggyB) --------
				# Beim Neuladen (Felder aus 3/4 bleiben nicht gespeichert)
				sScenarioName = CvUtil.getScriptData(CyMap().plot(0, 0), ["S", "t"])
				if sScenarioName == "SchmelzEuro" or sScenarioName == "SchmelzWelt":
						Schmelz.onLoadGame(sScenarioName)

				# --------- BTS --------
				CvAdvisorUtils.resetNoLiberateCities()

				# Start PB Mod Copy
				global iPlayerOptionCheck
				# Attention, for iPlayerOptionCheck = 1 you will check aggainst
				# the option values stored in the save file, but not the current one!
				iPlayerOptionCheck = 8   # 1 = 1/4 sec
				if CvUtil.isPBMod() and "__ee_whip_handle" in self.__dict__:
					CyAudioGame().Destroy2DSound(self.__ee_whip_handle)
					del self.__dict__["__ee_whip_handle"]

				# End PB Mod Copy

				return 0

		def logAIGameHeader(self, szMode):
				# PAE 7.24 Kopfzeile im KI-Log: Version, Karte bzw. Szenario, Groesse, Schwierigkeit, Tempo, Optionen
				pGame = gc.getGame()
				pMap = CyMap()
				szVersion = CyTranslator().getText("TXT_KEY_MISC_PAE_VERSION", ()).encode("latin-1", "replace")
				szMapScript = pMap.getMapScriptName().encode("latin-1", "replace")
				szScenario = CvUtil.getScriptData(pMap.plot(0, 0), ["S", "t"], "")
				if not szScenario:
						szScenario = "-"
				szSize = gc.getWorldInfo(pMap.getWorldSize()).getType().replace("WORLDSIZE_", "")
				szHandicap = gc.getHandicapInfo(pGame.getHandicapType()).getType().replace("HANDICAP_", "")
				szSpeed = gc.getGameSpeedInfo(pGame.getGameSpeedType()).getType().replace("GAMESPEED_", "")
				szEra = gc.getEraInfo(pGame.getStartEra()).getType().replace("ERA_", "")
				iHumans = 0
				for iPlayer in range(gc.getMAX_CIV_PLAYERS()):
						if gc.getPlayer(iPlayer).isAlive() and gc.getPlayer(iPlayer).isHuman():
								iHumans += 1
				lOptions = []
				for iOption in range(GameOptionTypes.NUM_GAMEOPTION_TYPES):
						if pGame.isOption(GameOptionTypes(iOption)):
								lOptions.append(gc.getGameOptionInfo(iOption).getType().replace("GAMEOPTION_", ""))
				pGame.logAIDecision(1, "SPIEL %s: %s | Karte %s, PAE-Szenario %s, Groesse %s %dx%d, Schwierigkeit %s, Tempo %s, Startaera %s, Jahr %d, Voelker %d davon Menschen %d, KI-Log-Stufe %d | Optionen %s" % (
						szMode, szVersion, szMapScript, szScenario, szSize, pMap.getGridWidth(), pMap.getGridHeight(), szHandicap, szSpeed, szEra,
						pGame.getGameTurnYear(), pGame.countCivPlayersAlive(), iHumans, gc.getDefineINT("PAE_AI_LOG"), ", ".join(lOptions) or "keine"))

		# +++++ PAE Debug: disband/delete things (for different reasons: CtD or OOS)
		def onGameStartAndKickSomeAss(self):
				# pass

				iRange = gc.getMAX_PLAYERS()
				for iPlayer in range(iRange):
						pPlayer = gc.getPlayer(iPlayer)
						if pPlayer is not None and not pPlayer.isNone() and pPlayer.isAlive():
								#if pPlayer.isBarbarian():
										# Units
										# if not pPlayer.isHuman():
										lUnits = PyPlayer(pPlayer.getID()).getUnitList()
										for pUnit in lUnits:
												if pUnit is not None and not pUnit.isNone():
														eUnitType = pUnit.getUnitType()
														if (
																eUnitType == gc.getInfoTypeForString("UNIT_TRADE_MERCHANT")
															or eUnitType == gc.getInfoTypeForString("UNIT_TRADE_MERCHANTMAN")
															or eUnitType == gc.getInfoTypeForString("UNIT_EMIGRANT")
															or eUnitType == gc.getInfoTypeForString("UNIT_STRANDGUT")
															or eUnitType == gc.getInfoTypeForString("UNIT_GOLDKARREN")
															or eUnitType == gc.getInfoTypeForString("UNIT_HORSE")
															or eUnitType == gc.getInfoTypeForString("UNIT_HUNTER")
															or eUnitType == gc.getInfoTypeForString("UNIT_SUPPLY_FOOD")
														):
																pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
																pUnit = None
								# City buildings
								#iNumCities = pPlayer.getNumCities()
								#for iCity in range(iNumCities):
								#		pCity = pPlayer.getCity(iCity)
								#		if not pCity.isNone():
								#				#Range2 = gc.getNumBuildingInfos()
								#				# for iBuilding in range (iRange2):
								#				#  pCity.setNumRealBuilding(iBuilding,0)
								#				iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
								#				if pCity.isHasBuilding(iBuilding):
								#						pCity.setNumRealBuilding(iBuilding, 0)

				"""
				# Remove a certain improvement from all plots
				for i in xrange(CyMap().numPlots()):
						loopPlot = CyMap().plotByIndex(i)
						if loopPlot.getImprovementType() == gc.getInfoTypeForString("IMPROVEMENT_MINE"):
								loopPlot.setImprovementType(-1)
				"""
				"""
				# Remove a certain terrains/features from all plots
				for i in xrange(CyMap().numPlots()):
						loopPlot = CyMap().plotByIndex(i)
						if loopPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_RIVER"): loopPlot.setFeatureType(-1,0)
						if loopPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_RIVER_FORD"): loopPlot.setFeatureType(-1,0)
						if loopPlot.getTerrainType() == gc.getInfoTypeForString("TERRAIN_RIVER"): loopPlot.setTerrainType(1,1,1)
						if loopPlot.getTerrainType() == gc.getInfoTypeForString("TERRAIN_RIVER_FORD"): loopPlot.setTerrainType(1,1,1)
				"""

		def onGameStart(self, argsList):
				'Called at the start of the game'

				# +++++ PAE Debug: disband/delete things to check CtD reasons)
				# self.onGameStartAndKickSomeAss()

				# force deactivation, otherwise CtD when choosing a religion with forbidden tech require
				gc.getGame().setOption(gc.getInfoTypeForString("GAMEOPTION_PICK_RELIGION"), False)

				# PAE - River tiles
				#self.bRiverTiles_WaitOnMainInterface = True

				# PAE_Lists needs to be initialised
				L.init()
				# PAE_Trade needs to be initialised
				PAE_Trade.init()

				PAE_Christen.init()

				# PAE 7.24 Kopfzeile im KI-Log
				self.logAIGameHeader("neu gestartet")

				### Starting points part 2 ###
				MapName = CyMap().getMapScriptName()
				sScenarioName = CvUtil.getScriptData(CyMap().plot(0, 0), ["S", "t"])
				if not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ADVANCED_START) and gc.getGame().getGameTurnYear() == gc.getDefineINT("START_YEAR"):
						MapName = ""
						bPlaceCivs = True
						bPlaceBarbs = True
						# PAE Maps
						if sScenarioName == "EuropeStandard":
								MapName = "StartingPoints_EuropeStandard.xml"
						elif sScenarioName == "EuropeMini":
								MapName = "StartingPoints_EuropeMini.xml"
						elif sScenarioName == "EuropeMedium":
								MapName = "StartingPoints_EuropeMedium.xml"
						elif sScenarioName == "EuropeLarge":
								MapName = "StartingPoints_EuropeLarge.xml"
						elif sScenarioName == "EuropeSmall":
								MapName = "StartingPoints_EuropeSmall.xml"
						elif sScenarioName == "SchmelzEuro":
								MapName = "StartingPoints_EuropeLarge.xml"
						elif sScenarioName == "EuropeXL":
								MapName = "StartingPoints_EuropeXL.xml"
						elif sScenarioName == "Eurasia":
								MapName = "StartingPoints_Eurasia.xml"
						elif sScenarioName == "EurasiaXL":
								MapName = "StartingPoints_EurasiaXL.xml"
						elif sScenarioName == "EurasiaXL52":
								MapName = "StartingPoints_EurasiaXL_52CIVs.xml"
						elif sScenarioName == "EurasiaHugeJD":
								MapName = "StartingPoints_EurasiaHuge_JD.xml"
						# PAE 7.23: deaktiviert, Random-Karten sollen zufaellig bleiben
						# spaeter per Option oder Popup bei Spielstart einschalten
						# Eurasia XXL Custom ohne Kennung, nach Kartengroesse, nur ohne Staedte
						# elif sScenarioName == "" and CyMap().getGridWidth() == 169 and CyMap().getGridHeight() == 91 and gc.getGame().getNumCities() == 0:
						#    MapName = "StartingPoints_EurasiaXXL.xml"
						# Eurasia XXXL Random ohne Kennung, Startpunkte der 52 CIVs Karte
						# elif sScenarioName == "" and CyMap().getGridWidth() == 205 and CyMap().getGridHeight() == 120 and gc.getGame().getNumCities() == 0:
						#    MapName = "StartingPoints_EurasiaXXXL.xml"
						# elif sScenarioName == "EasternMed":
						#    MapName = "StartingPoints_EasternMed.xml"
						#    bPlaceCivs = False
						# iRange = gc.getMAX_PLAYERS()
						# for iPlayer in range(iRange):
						# player = gc.getPlayer(iPlayer)
						# if player.isAlive() and player.isHuman():
								# CyInterface().addMessage(iPlayer,False,15,"Loaded map name "+MapName,'',0,'Art/Interface/Buttons/General/warning_popup.dds',ColorTypes(gc.getInfoTypeForString("COLOR_RED")), 1, 1, True,True)
						if MapName != "":
								Debugging = False
								AddPositionsToMap = False
								MyFile = open(os.path.join("Mods", PAEMod, "Assets", "XML","Misc",MapName))
								StartingPointsUtil.ReadMyFile(MyFile, Debugging, AddPositionsToMap, bPlaceCivs, bPlaceBarbs)
								MyFile.close()
				# --------------------------------

				# Scenarios
				if sScenarioName == "480BC":
						# Athen soll Getreideplot (links von Athen) bekommen
						gc.getPlayer(1).getCity(0).alterWorkingPlot(5)
				elif sScenarioName == "WarOfDiadochiJD":
						Diadochi_JD.onGameStart()
				elif sScenarioName == "EurasiaXXXLCivs":
						EurasiaXXXLCivs.onGameStart()
				elif sScenarioName == "WegDerGoten":
						WegDerGoten.onGameStart()

				# Tiefsee setzen
				if sScenarioName == "":
						PAE_Turn_Features.doPlaceDeepOcean()
						# PAE 7.22: Kupfer, Zinn oder Blei, Eisen und Nahrung beim Start
						PAE_StartBonus.doStartBonus()

				# 22.08.2026: No goody huts (even in scenarios)
				if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_GOODY_HUTS):
					iImprovement = gc.getInfoTypeForString("IMPROVEMENT_GOODY_HUT")
					iMapW = gc.getMap().getGridWidth()
					iMapH = gc.getMap().getGridHeight()
					for x in range(iMapW):
						for y in range(iMapH):
							loopPlot = gc.getMap().plot(x, y)
							if not loopPlot.isNone():
								if loopPlot.getImprovementType() == iImprovement:
									loopPlot.setImprovementType(-1)

				# +++++ Special dawn of man texts for Szenario Maps in PAE in Screens/CvDawnOfMan.py ++++++++++++++++++++++++++++++++
				# if (gc.getGame().getGameTurnYear() == gc.getDefineINT("START_YEAR") and not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_ADVANCED_START)):
				iEra = gc.getGame().getStartEra()
				lTechs = [
						gc.getInfoTypeForString("TECH_NONE"),
						gc.getInfoTypeForString("TECH_TECH_INFO_1"),
						gc.getInfoTypeForString("TECH_TECH_INFO_2"),
						gc.getInfoTypeForString("TECH_TECH_INFO_4"),
						gc.getInfoTypeForString("TECH_TECH_INFO_5"),
						gc.getInfoTypeForString("TECH_TECH_INFO_6"),
						gc.getInfoTypeForString("TECH_TECH_INFO_7"),
						gc.getInfoTypeForString("TECH_TECH_INFO_8"),
						gc.getInfoTypeForString("TECH_TECH_INFO_9"),
						gc.getInfoTypeForString("TECH_TECH_INFO_10"),
						#gc.getInfoTypeForString("TECH_CITY_STATE"),
				]
				lTechsReli = [
						gc.getInfoTypeForString("TECH_RELIGION_NORDIC"),
						gc.getInfoTypeForString("TECH_RELIGION_CELTIC"),
						gc.getInfoTypeForString("TECH_RELIGION_HINDU"),
						gc.getInfoTypeForString("TECH_RELIGION_EGYPT"),
						gc.getInfoTypeForString("TECH_RELIGION_SUMER"),
						gc.getInfoTypeForString("TECH_RELIGION_GREEK"),
						gc.getInfoTypeForString("TECH_RELIGION_PHOEN"),
						gc.getInfoTypeForString("TECH_RELIGION_ROME"),
						gc.getInfoTypeForString("TECH_DUALISMUS"),
						gc.getInfoTypeForString("TECH_MONOTHEISM"),
						gc.getInfoTypeForString("TECH_ASKESE"),
						gc.getInfoTypeForString("TECH_MEDITATION"),
				]
				iTechRome = gc.getInfoTypeForString("TECH_ROMAN")
				iTechGreek = gc.getInfoTypeForString("TECH_GREEK")
				lCivsRome = [
						gc.getInfoTypeForString("CIVILIZATION_ROME"),
						gc.getInfoTypeForString("CIVILIZATION_ETRUSCANS"),
				]
				lCivsGreek = [
						gc.getInfoTypeForString("CIVILIZATION_GREECE"),
						gc.getInfoTypeForString("CIVILIZATION_ATHENS"),
						gc.getInfoTypeForString("CIVILIZATION_SPARTA"),
						gc.getInfoTypeForString("CIVILIZATION_THEBAI"),
						gc.getInfoTypeForString("CIVILIZATION_MACEDONIA"),
				]

				# +++++ Corrections in scenarios ++++++++++++++++++++++++++++++++
				iRange = gc.getMAX_PLAYERS()
				for iPlayer in range(iRange):
						player = gc.getPlayer(iPlayer)
						if player.isAlive():
								# Flunky: (unit, pIter) statt for range
								# +++++ Correct naming for units (not available in BTS)
								(unit, pIter) = player.firstUnit(False)
								while unit:
										UnitText = unit.getName()
										if UnitText[:7] == "TXT_KEY":
												sz = UnitText.split()
												sTranslatedName = CyTranslator().getText(str(sz[0]), ("",))
												unit.setName(sTranslatedName)
										# PAE Debug: delete certain units
										# if player.getUnit(j).getUnitType() == gc.getInfoTypeForString("UNIT_TRADE_MERCHANT"):
										#   player.getUnit(j).doCommand(CommandTypes.COMMAND_DELETE, 1, 1)

										# Handelskarren CityID eintragen
										# if unit.getUnitType() == gc.getInfoTypeForString("UNIT_TRADE_MERCHANT"):
										#   pPlot = unit.plot()
										#   if pPlot.isCity():
										#     #unit.setScriptData(str(pPlot.getPlotCity().getID()))
										#     CvUtil.addScriptData(unit, "c", pPlot.getPlotCity().getID()) # CityID

										(unit, pIter) = player.nextUnit(pIter, False)

								# Flunky: Einrueckung angepasst
								# Trait-Gebaeude ueberpruefen
								PAE_City.doCheckGlobalTraitBuildings(iPlayer)

								# Flunky: (city, pIter) statt for range
								# +++++ Check city status
								# und Trait-Gebaeude / trait buildings
								(loopCity, pIter) = player.firstCity(False)
								while loopCity:
										if not loopCity.isNone() and loopCity.getOwner() == player.getID():  # only valid cities
												PAE_City.doCheckCityState(loopCity)
												PAE_City.doCheckTraitBuildings(loopCity)
										(loopCity, pIter) = player.nextCity(pIter, False)

								# Start in spaeterer Aera -> unerforschbare und Relitechs entfernen
								# Start in later era -> remove unresearchable and religious techs
								# Scenarios ausgeschlossen!!!
								if sScenarioName == "":
										iTeam = player.getTeam()
										pTeam = gc.getTeam(iTeam)
										for iTech in lTechs:
												pTeam.setHasTech(iTech, 0, iPlayer, 0, 0)
										if iEra > 0:
												for iTech in lTechsReli:
														pTeam.setHasTech(iTech, 0, iPlayer, 0, 0)
										if player.getCivilizationType() not in lCivsRome:
												pTeam.setHasTech(iTechRome, 0, iPlayer, 0, 0)
										if player.getCivilizationType() not in lCivsGreek:
												pTeam.setHasTech(iTechGreek, 0, iPlayer, 0, 0)

								if player.isHuman():
										# 7.19.2 Freie Leaderwahl, DawnOfMan kommt danach
										if not PAE_FreeLeader.doPopup(iPlayer):
												PAE_FreeLeader.doDawnOfMan(iPlayer)

				# Flunky: sollte eigentlich problemlos gehen
				# ++++ Das Zedernholz benoetigt Savanne. Da es in den BONUS-Infos nicht funktioniert, muss es manuell gemacht werden
				#feat_forest = gc.getInfoTypeForString("FEATURE_SAVANNA")
				#bonus_zedern = gc.getInfoTypeForString("BONUS_ZEDERNHOLZ")
				#iDarkIce = gc.getInfoTypeForString("FEATURE_DARK_ICE")

				#for i in xrange(CyMap().numPlots()):
				#		loopPlot = CyMap().plotByIndex(i)
				#		#if loopPlot is not None and not loopPlot.isNone():
				#		if loopPlot.getFeatureType() == iDarkIce: continue
				#		if loopPlot.getBonusType(-1) == bonus_zedern and loopPlot.getFeatureType() != feat_forest:
				#			 loopPlot.setFeatureType(feat_forest,1)
				# -----------

				# River-Feature: Fluss soll zu River (TODO: auskommentieren/entfernen wenn es die Fluss-DLL gibt)
				#iTerrainRiver = gc.getInfoTypeForString("TERRAIN_RIVER")
				#iTerrainRiverFord = gc.getInfoTypeForString("TERRAIN_RIVER_FORD")
				#iTerrainCoast = gc.getInfoTypeForString("TERRAIN_COAST")
				#for i in xrange(CyMap().numPlots()):
				#		loopPlot = CyMap().plotByIndex(i)
				#		if loopPlot.getTerrainType() == iTerrainRiver: loopPlot.setTerrainType(iTerrainCoast,1,1)
				#		elif loopPlot.getTerrainType() == iTerrainRiverFord: loopPlot.setTerrainType(iTerrainCoast,1,1)
				# -----------

				# Nach dem BTS DawnOfMan PopUp
				if sScenarioName == "WegDerGoten":
						WegDerGoten.DawnOfMan()

				# BTS Standard
				if gc.getGame().isPbem():
						iRange = gc.getMAX_PLAYERS()
						for iPlayer in range(iRange):
								pPlayer = gc.getPlayer(iPlayer)
								if pPlayer is not None and not pPlayer.isNone() and pPlayer.isAlive() and pPlayer.isHuman():
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_DETAILS)
										popupInfo.setOption1(True)
										popupInfo.addPopup(iPlayer)

				CvAdvisorUtils.resetNoLiberateCities()

		def onGameEnd(self, argsList):
				'Called at the End of the game'
				CvUtil.pyPrint("Game is ending")
				return

		# this is a LOCAL function !!!
		def onBeginGameTurn(self, argsList):
				'Called at the beginning of the end of each turn'
				iGameTurn = argsList[0]
				## AI AutoPlay ##
				if CyGame().getAIAutoPlay() == 0:
						CvTopCivs.CvTopCivs().turnChecker(iGameTurn)
				## AI AutoPlay ##
				# CvTopCivs.CvTopCivs().turnChecker(iGameTurn)

				## PB Mod ##
				if CvUtil.isPBMod():
						genEndTurnSave(iGameTurn, self.latestPlayerEndsTurn)
						self.bGameTurnProcessing = True
				## PB Mod ##

				# Historische Texte ---------
				PAE_Turn_Features.doHistory()

		# global
		def onEndGameTurn(self, argsList):
				'Called at the end of the end of each turn'
				iGameTurn = argsList[0]

				# PAE Debug Mark 1 begin
				if not bPAEDebugMark1:

					if bPAETimeCheck:
						start = time.clock()

					# Special Scripts for PAE Scenarios
					sScenarioName = L.sScenarioName
					if sScenarioName != "":
						if sScenarioName == "PeloponnesianWar":
							PeloponnesianWar.onEndGameTurn(iGameTurn)
						# ---------------- Schmelzen 3/4 (BoggyB) --------
						elif sScenarioName == "SchmelzEuro" or sScenarioName == "SchmelzWelt":
							Schmelz.onEndGameTurn(iGameTurn, sScenarioName)
						elif sScenarioName == "PeloponnesianWarKeinpferd":
							PeloponnesianWarKeinpferd.onEndGameTurn(iGameTurn)
						elif sScenarioName == "WarOfDiadochiJD":
							Diadochi_JD.onEndGameTurn(iGameTurn)
						elif sScenarioName == "SecondPunicWar":
							SecondPunicWar.onEndGameTurn(iGameTurn)


					# PAE Trade Cities Special Bonus
					#if gc.getGame().getGameTurnYear() > -2400:
					if gc.getGame().getProjectCreatedCount(gc.getInfoTypeForString("PROJECT_SILKROAD")):
						PAE_Trade.init()  # Zaehler jede Runde aus ScriptData neu zaehlen (MP-sicher)
						if iGameTurn % 8 == 0:
							PAE_Trade.addCityWithSpecialBonus(iGameTurn)
						PAE_Trade.doUpdateCitiesWithSpecialBonus(iGameTurn)

					# PAE V: Treibgut -> Strandgut
					PAE_Turn_Features.doStrandgut()

					# PAE Disasters / Katastrophen
					if not (gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_DISASTERS) or gc.getGame().isGameMultiPlayer()):
						PAE_Disasters.doGenerateDisaster(iGameTurn)

					# Seewind / Fair wind ----
					if iGameTurn % 30 == 0:
						PAE_Turn_Features.doSeewind()

					if not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_BARBARIANS):
						# PAE 7.23 barbarische Handelskarren
						if iGameTurn % 5 == 0:
							PAE_Barbaren.doBarbTrade()
						if iGameTurn % 10 == 0:
							# Seevoelker erschaffen: Langboot + Axtkrieger oder Axtkaempfer | -1400 bis -800
							if gc.getGame().getGameTurnYear() > -1400 and gc.getGame().getGameTurnYear() < -800:
								PAE_Barbaren.doSeevoelker()
								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Seevoelker erstellt",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

							# Wikinger (790-1070) erschaffen: Langboot + Berserker
							if gc.getGame().getGameTurnYear() >= 600:
								PAE_Barbaren.doVikings()
								# ***TEST***
								#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Wikinger erstellt",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

					# Huns | Hunnen erschaffen: Hunnischer Reiter | ab 250 AD  ---------
					PAE_Barbaren.doHuns()

					# Handelsposten erzeugen Kultur
					# Berberloewen erzeugen
					# PAE V: Treibgut erstellen
					# PAE V: Barbarenfort erstellen
					# Wildpferde, Wildelefanten, Wildkamele ab PAE V
					# Barbarenfort beleben (PAE V Patch 4)
					# Wilde Tiere erstellen
					# Goody Huts verteilen
					# Olympic Games (PAE 6.3)
					PAE_Turn_Features.doPlotFeatures()

					# Christentum gruenden
					if sScenarioName == "WegDerGoten":
						if gc.getGame().getGameTurnYear() >= -10 and not PAE_Christen.bChristentum:
								WegDerGoten.setChristentum()
					else:
						if gc.getGame().getGameTurnYear() >= 0:
							if not PAE_Christen.bChristentum:
								PAE_Christen.setHolyCity()

					# Religionsverbreitung monotheistischer Religionen
					if sScenarioName == "WegDerGoten" and PAE_Christen.bChristentum:
							WegDerGoten.doSpreadReligion()
					else:
						PAE_Christen.doSpreadReligion()

					# PAE 7.13 Rename CIVs (changePlayer,changeTeam,changeCiv,setPlayer,setTeam,setCiv) in Late Antiquity for Early Middle Ages
					PAE_RenameCIVs.doRenameCIVs()

					if bPAETimeCheck:
						print("Dauer (onEndGameTurn), iGameTurn: %d" % iGameTurn, time.clock() - start)

				# PAE Debug Mark 1 end

				## PB Mod ##
				if CvUtil.isPBMod(): self.bGameTurnProcessing = False

		# global
		def onBeginPlayerTurn(self, argsList):
				'Called at the beginning of a players turn'
				iGameTurn, iPlayer = argsList
				pPlayer = gc.getPlayer(iPlayer)
				pTeam = gc.getTeam(pPlayer.getTeam())

				# Python Single Player Instanzen (Update auf ScriptData-Basis für MP Spiele)
				# Reset InstanceModifier (Fighting Promotions, Hiring costs for mercenaries)
				#PAE_Unit.PAEInstanceFightingModifier = [] # -> in PAE_Unit.stackDoTurn
				#PAE_Mercenaries.PAEInstanceHiringModifier = {} # -> hier in dieser Funktion
				#PAE_Mercenaries.PAEMercComission = {} # -> hier in dieser Funktion
				#PAE_City.PAEStatthalterTribut = {}    # -> onCityDoTurn

				# ------- Scenario PeloponnesianWarKeinpferd Events Poteidaia, Megara, Plataiai, Syrakus
				sScenarioName = L.sScenarioName
				if sScenarioName == "PeloponnesianWarKeinpferd":
						PeloponnesianWarKeinpferd.onBeginPlayerTurn(iGameTurn, pPlayer)
				elif sScenarioName == "WarOfDiadochiJD":
						Diadochi_JD.onBeginPlayerTurn(iGameTurn, iPlayer)
				elif sScenarioName == "WegDerGoten":
						WegDerGoten.onBeginPlayerTurn(iGameTurn, iPlayer)

				# -- TEST MESSAGES

				# if CyInterface().isOOSVisible():
				#   CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("OOS-Fehler - Player",iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("MaxPlayers",gc.getMAX_PLAYERS())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pPlayer.getName(),pPlayer.getCurrentResearch())), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Testsachen zu Testwecken:
				#if iPlayer == gc.getGame().getActivePlayer():
				#	# test events
				#	iEvent = gc.getInfoTypeForString("EVENTTRIGGER_CITY_FIRE") #EVENTTRIGGER_NORDIC_MOOR
				#	pPlayer.trigger(iEvent)

				#	CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Barbi",gc.getLeaderHeadInfo(gc.getInfoTypeForString("LEADER_BARBARIAN")).getWonderVictoryWeight())), None, 2, None, ColorTypes(10), 0, 0, False, False)



				# PAE Debug Mark 2 begin
				if not bPAEDebugMark2:

					if bPAETimeCheck:
						start = time.clock()

					# PAE 7.11d: PAEMercComission: Reset Söldner / Hiring Mercenaries
					if CvUtil.getScriptData(pPlayer, ["merc"], 0):
							CvUtil.removeScriptData(pPlayer, "merc")
					# PAE 7.11d: PAEInstanceHiringModifier
					if CvUtil.getScriptData(pPlayer, ["hire"], 0):
							CvUtil.removeScriptData(pPlayer, "hire")

					# PAE 7.23 Kapitulation belagerter Staedte unter 50 Prozent Loyalitaet, vor den Stadtrunden
					PAE_City.doCapitulationCheck(iPlayer)
					# PAE 7.23 Buergerkrieg unter 50 Prozent Loyalitaet ohne Feind vor der Stadt
					PAE_City.doLoyaltyCivilWarCheck(iPlayer)
					# 7.23 KI schleift uebergelaufene Staedte mit schlechter Lage
					PAE_City.doRazeBadSiteCheck(iPlayer)

					# -- Prevent BTS TECH BUG/Forschungsbug: AI chooses Tech if -1 -> 50% to push
					# Checke nur die erst möglichen 5 Techs
					if iPlayer != gc.getBARBARIAN_PLAYER() and not pPlayer.isHuman() and pPlayer.getCurrentResearch() == -1:
							if CvUtil.myRandom(2, "Forschungsbug") == 0:
									techs = []
									iRange = gc.getNumTechInfos()
									for iTech in range(iRange):
											if not pTeam.isHasTech(iTech) and pPlayer.canResearch(iTech, False):
													iCost = pTeam.getResearchLeft(iTech)
													#if iCost >= 0:
													techs.append((iCost, iTech))
											if len(techs) > 4: break

									if len(techs):
											techs.sort()
											iTech = techs[0][1]
											#pPlayer.clearResearchQueue()
											#pTeam.changeResearchProgress(iTech, 1, iPlayer)
											pPlayer.pushResearch (iTech, True)


					# --- Automated trade routes for HI (Boggy)
					# if pPlayer.isHuman():
					#    (pLoopUnit, pIter) = pPlayer.firstUnit(False)
					#    while pLoopUnit:
					#        if pLoopUnit.getUnitType() in L.LTradeUnits:
					#            PAE_Trade.doAutomateMerchant(pLoopUnit)
					#        (pLoopUnit, pIter) = pPlayer.nextUnit(pIter, False)

					# +++++ STACKs ---------------------------------------------------------
					# PAE IV: Healer aufladen
					# PAE V: Staedte sind extra
					# PAE VII: PAEInstanceFightingModifier setzen
					if iPlayer > -1:
							PAE_Unit.stackDoTurn(iPlayer, iGameTurn)

					# +++++ AI Marodeure anpassen UNITAI_EXPLORE / UNITAI_PILLAGE / UNITAI_ATTACK
					# if iPlayer > -1:
							# if not gc.getPlayer(iPlayer).isHuman():
							# lUnits = PyPlayer(iPlayer).getUnitList()
							# for iUnits in range(len(lUnits)):
							# pUnit = gc.getPlayer(iPlayer).getUnit(lUnits[iUnits].getID())
							# if pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_AXEMAN_MARODEUR") or pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SWORDSMAN_MARODEUR"):
							# xPlot = gc.getMap().plot(pUnit.getX(), pUnit.getY())
							# # Im eigenen Land soll sie zuerst ausser Landes gebracht werden
							# if xPlot.getOwner() == pUnit.getOwner():
							# pUnit.setUnitAIType(UnitAITypes.UNITAI_EXPLORE) # UNITAI_EXPLORE
							# # Im feindlichen Land soll sie dann Pluendern / UNITAI_PIRATE_SEA geht nicht
							# elif xPlot.getOwner() > -1 and xPlot.getOwner() != gc.getBARBARIAN_PLAYER():
							# if xPlot.getImprovementType() > -1:
							# pUnit.setUnitAIType(UnitAITypes.UNITAI_PILLAGE)
							# else:
							# pUnit.setUnitAIType(UnitAITypes.UNITAI_ATTACK)

					# +++++ Angesiedelte Sklaven -> Rebellen/Gladiatoren / Buerger / Gladiatoren / Reservistensterben ---
					# Check: 20% pro Runde
					if iPlayer != -1 and iPlayer != gc.getBARBARIAN_PLAYER() and CvUtil.myRandom(5, "SettledSlaveCheck") == 1:
							(loopCity, pIter) = pPlayer.firstCity(False)
							while loopCity:
									if not loopCity.isNone() and loopCity.getOwner() == iPlayer:
											PAE_City.doSettledSlavesAndReservists(loopCity)
									(loopCity, pIter) = pPlayer.nextCity(pIter, False)
							# Stehende Sklaven / unsettled slaves
							PAE_Unit.unsettledSlaves(iPlayer)
					# Sklaven und Gladiatoren (REBELLEN) Ende ---

					# -- Missionare fuer verwandte CIVs ---------
					if gc.getGame().getGameTurnYear() == -1200:
							PAE_City.doMissionaryForCivs(iPlayer)

					# ***TEST***
					#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pPlayer.getName(),pPlayer.getAnarchyTurns())), None, 2, None, ColorTypes(10), 0, 0, False, False)

					# ------ Anarchie wenn mehr als die Haelfte der Staedte revoltieren (mehr als 1 Stadt) oder von der Pest heimgesucht werden - 33 %
					# nur wenn nicht schon Anarchie herrscht
					if pPlayer.getAnarchyTurns() <= 0:
							PAE_Turn_Features.doRevoltAnarchy(iPlayer)

					# +++++ HI-Hegemon TECH Vasallenfeature (Chance 10% every 5th round, PAE 7.24) / Vassal Tech
					if iGameTurn % 5 == 0:
							# PAE 7.24 nicht ohne Techhandel
							if pPlayer.isHuman() and not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_TECH_TRADING):
									iTech = gc.getInfoTypeForString("TECH_VASALLENTUM")
									iTeam = pPlayer.getTeam()
									pTeam = gc.getTeam(iTeam)
									if pTeam.isHasTech(iTech):

											# Vasallen finden
											iRange = gc.getMAX_PLAYERS()
											for iVassal in range(iRange):
													vPlayer = gc.getPlayer(iVassal)
													if vPlayer.isAlive():
															iTeam = vPlayer.getTeam()
															vTeam = gc.getTeam(iTeam)
															if vTeam.isVassal(pTeam.getID()):
																	TechArray = []
																	if CvUtil.myRandom(10, "Vasallenfeature") == 1:
																			# Tech raussuchen, die der Vasall nicht hat
																			iTechNum = gc.getNumTechInfos()
																			for j in range(iTechNum):
																					if pTeam.isHasTech(j) and not vTeam.isHasTech(j):
																							if vPlayer.canResearch(j, True):
																									if gc.getTechInfo(j) is not None:
																											if gc.getTechInfo(j).isTrade():
																													TechArray.append(j)

																	if TechArray:
																			iTechRand = CvUtil.myRandom(len(TechArray), "Vasallenfeature2")
																			iTech = TechArray[iTechRand]
																			# the more CIVs do have this tech, the cheaper
																			iFaktor = gc.getGame().countKnownTechNumTeams(iTech)
																			if iFaktor < 2:
																					iFaktor = 2
																			iTechCost = int(gc.getTechInfo(iTech).getResearchCost() / iFaktor)
																			# Attitude to Player
																			iAttitude = CyGame().getSymbolID(FontSymbols.POWER_CHAR) + 4 + vPlayer.AI_getAttitude(iPlayer)
																			# 7.19.2 Stimmung als Text anzeigen
																			szAttitude = gc.getAttitudeInfo(vPlayer.AI_getAttitude(iPlayer)).getDescription()

																			popupInfo = CyPopupInfo()
																			popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
																			popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_VASSAL_TECH", (vPlayer.getName(),
																												vPlayer.getCivilizationShortDescription(0), gc.getTechInfo(iTech).getDescription(), iTechCost, iAttitude, szAttitude)))
																			popupInfo.setData1(iPlayer)
																			popupInfo.setData2(iVassal)
																			popupInfo.setData3(iTech)
																			popupInfo.setFlags(iTechCost)
																			popupInfo.setOnClickedPythonCallback("popupVassalTech")  # EntryPoints/CvScreenInterface und CvGameUtils / 702
																			popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_VASSAL_TECH_YES", ("",)), "")
																			popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_VASSAL_TECH_HALF_MONEY", (int(iTechCost / 2), iTechCost)), "")
																			popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_VASSAL_TECH_MONEY", (iTechCost, iTechCost)), "")
																			popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_VASSAL_TECH_NO", ("",)), "")
																			popupInfo.addPopup(iPlayer)

																			# max eine Techanfrage
																			break

					if bPAETimeCheck:
						print("Dauer (onBeginPlayerTurn), iPlayer: %d" % iPlayer, time.clock() - start)

				# PAE Debug Mark 2 end

				## PB Mod ## 
				if CvUtil.isPBMod() and gc.getPlayer(iPlayer).isHuman():
						self.latestPlayerEndsTurn = iPlayer

############################################
		# global
		def onEndPlayerTurn(self, argsList):
				'Called at the end of a players turn'
				iGameTurn, iPlayer = argsList
				pPlayer = gc.getPlayer(iPlayer)

				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pPlayer.getName(),pPlayer.calculateGoldRate())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Gold",pPlayer.getGold())), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# XXX TEST PIE
				#if pPlayer.isHuman():
				#		iSum = 0
				#		iChristentum = gc.getInfoTypeForString("RELIGION_CHRISTIANITY")
				#		iNumPlayers = gc.getMAX_PLAYERS()
				#		for i in range(iNumPlayers):
				#				loopPlayer = gc.getPlayer(i)
				#				(loopCity, pIter) = loopPlayer.firstCity(False)
				#				while loopCity:
				#						if not loopCity.isNone() and loopCity.getOwner() == i:  # only valid cities
				#								if loopCity.isHasReligion(iChristentum):
				#										iSum += 1
				#						(loopCity, pIter) = loopPlayer.nextCity(pIter, False)
				#		CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Christliche CITIES",iSum)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# PAE Debug Mark 3 begin
				if not bPAEDebugMark3:

					if bPAETimeCheck:
						start = time.clock()

					# --- Automated trade routes for HI (Boggy)
					# if pPlayer.isHuman():
					#    (pLoopUnit, pIter) = pPlayer.firstUnit(False)
					#    while pLoopUnit:
					#        if pLoopUnit.getUnitType() in L.LTradeUnits:
					#            PAE_Trade.doAutomateMerchant(pLoopUnit)
					#        (pLoopUnit, pIter) = pPlayer.nextUnit(pIter, False)

					# +++++ Special inits for Szenario Maps in PAE ++++++++++++++++++++++++++++++++
					sScenarioName = L.sScenarioName
					if sScenarioName == "FirstPunicWar":
							FirstPunicWar.onEndPlayerTurn(iPlayer, iGameTurn)
					elif sScenarioName == "SecondPunicWar":
							SecondPunicWar.onEndPlayerTurn(iPlayer, iGameTurn)
					elif sScenarioName == "PeloponnesianWarKeinpferd":
							PeloponnesianWarKeinpferd.onEndPlayerTurn(iPlayer, iGameTurn)

					# +++++ MAP Reveal to black fog - Kriegsnebel - Fog of War (FoW) - Karte schwarz zurueckfaerben
					if pPlayer is not None and not pPlayer.isBarbarian():
							PAE_Turn_Features.doFogOfWar(iPlayer, iGameTurn)

					# -- AI Commissions Mercenaries (AI Mercenaries)
					# not in first turn (scenarios)
					if not pPlayer.isHuman() and not pPlayer.isBarbarian():
							if iGameTurn > 1 and iGameTurn % 17 == 0:
									if gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_SOELDNERTUM")):
											iGold = pPlayer.getGold()
											if iGold > 500:
													if iGold > 2000:
															iChance = 50
													elif iGold > 1000:
															iChance = 40
													else:
															iChance = 30
													if CvUtil.myRandom(100, "AI Mercenaries") < iChance:
															iTargetPlayer = PAE_Mercenaries.doAIPlanAssignMercenaries(iPlayer, -1)
															# 20% gleich nochmal
															if CvUtil.myRandom(5, "AI Mercenaries2") == 1 and pPlayer.getGold() > 500:
																	PAE_Mercenaries.doAIPlanAssignMercenaries(iPlayer, iTargetPlayer)
																	# 20% ein drittes Mal damits interessant wird ;)
																	if CvUtil.myRandom(5, "AI Mercenaries3") == 1 and pPlayer.getGold() > 500:
																			PAE_Mercenaries.doAIPlanAssignMercenaries(iPlayer, iTargetPlayer)

					# Kriegslager soll alle x Runden Einheit erzeugen
					if iGameTurn > 1:
							PAE_Barbaren.createCampUnit(iPlayer, iGameTurn)

					# PAE 6.16: Triggering PAE events
					# PAE 7.24 nicht bei Keine Zufallsevents
					if not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_EVENTS):
							iEvent = -1
							iRand = CvUtil.myRandom(20, "Trigger PAE Events")
							if iRand < 2:
									iEvent = gc.getInfoTypeForString("EVENTTRIGGER_MOOR")
							elif iRand < 4:
									iEvent = gc.getInfoTypeForString("EVENTTRIGGER_MOORPROMO")
							elif iRand < 6:
									iEvent = gc.getInfoTypeForString("EVENTTRIGGER_BORDELL")

							if iEvent != -1: 
									pPlayer.trigger(iEvent)
									pPlayer.resetEventOccured(iEvent)
					# -------------------------------

					# MESSAGES: city growing (nur im Hot-Seat-Modus)
					if gc.getGame().isHotSeat():
							if pPlayer.isHuman():
									for pyCity in PyPlayer(iPlayer).getCityList():
											PAE_City.doMessageCityGrowing(pyCity.GetCy())

					# PAE 7.10
					PAE_Christen.doKonzile(iPlayer)

					# PAE 6.16 Ranged Combat / Range Attack / Fernangriff
					# PAE 7.10 in CvPlayerAI::AI_doTurnUnitsPre()
					if not pPlayer.isHuman():
							iRange = 1
							pTeam = gc.getTeam(pPlayer.getTeam())
							(loopUnit, pIter) = pPlayer.firstUnit(False)
							while loopUnit:
									if loopUnit.isRanged() and loopUnit.canAttack():
											pAttackPlot1 = []
											pAttackPlot2 = []
											iDamage = 50
											bDoRangeAttack = False
											# Plot holen
											plot = loopUnit.plot()
											# wenn Unit in der Stadt, immer verteidigen
											# wenn Unit alleine auf dem Feld, nicht angreifen sondern eher wegbewegen (AI choice)
											if plot.isCity() or plot.getNumUnits() > 1:
													bDoRangeAttack = True
											# Plots rundum checken
											if bDoRangeAttack:
												bDoRangeAttack = False
												iX = loopUnit.getX()
												iY = loopUnit.getY()
												for x in range(-iRange, iRange+1):
													for y in range(-iRange, iRange+1):
														loopPlot = plotXY(iX, iY, x, y)
														if loopPlot is not None and not loopPlot.isNone():
															iNumUnits = loopPlot.getNumUnits()
															if iNumUnits > 0:
																for i in range(iNumUnits):
																	iOwner = loopPlot.getUnit(i).getOwner()
																	if iOwner != iPlayer:
																		if pTeam.isAtWar(gc.getPlayer(iOwner).getTeam()):
																			iUnitDamage = loopPlot.getUnit(i).getDamage()
																			if iUnitDamage < iDamage:
																				if iUnitDamage == 0: pAttackPlot1.append(loopPlot)
																				else: pAttackPlot2.append(loopPlot)
																				bDoRangeAttack = True
																				break

											if bDoRangeAttack:
												pAttackPlot = []
												if len(pAttackPlot1):
													iRand = CvUtil.myRandom(len(pAttackPlot1), "onEndPlayerTurn (AI): Choose primary Plot for Ranged Combat")
													pAttackPlot.append(pAttackPlot1[iRand])
												elif len(pAttackPlot2):
													iRand = CvUtil.myRandom(len(pAttackPlot2), "onEndPlayerTurn (AI): Choose secondary Plot for Ranged Combat")
													pAttackPlot.append(pAttackPlot2[iRand])
						
												if len(pAttackPlot):
													loopUnit.rangeStrike(pAttackPlot[0].getX(), pAttackPlot[0].getY())
													#loopUnit.finishMoves()
					
									(loopUnit, pIter) = pPlayer.nextUnit(pIter, False)

					# PAE 7.15 Seeungeheuer
					if pPlayer.isBarbarian():
							PAE_Barbaren.doHideSeaMonsters()

					if bPAETimeCheck:
						print("Dauer (onEndPlayerTurn), iPlayer: %d" % iPlayer, time.clock() - start)

				# PAE Debug Mark 3 end

				# ++ Standard BTS ++
				if gc.getGame().getElapsedGameTurns() == 1:
						if gc.getPlayer(iPlayer).isHuman():
								if gc.getPlayer(iPlayer).canRevolution(0):
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_CHANGECIVIC)
										popupInfo.addPopup(iPlayer)

				CvAdvisorUtils.resetAdvisorNags()
				CvAdvisorUtils.endTurnFeats(iPlayer)
				# +++ -------

				# ----- CHECK CIV on Turn - change Team ID (0 = eg Romans) in gc.getPlayer(0).
				if self.bPAE_ShowMessagePlayerTurn:

						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pPlayer.getName(),iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)
						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pPlayer.getName(),gc.getMAX_PLAYERS())), None, 2, None, ColorTypes(10), 0, 0, False, False)

						showPlayer = iPlayer + 1
						if showPlayer >= gc.getMAX_PLAYERS():
								showPlayer = 0
						while not gc.getPlayer(showPlayer).isAlive():
								showPlayer += 1
								if showPlayer >= gc.getMAX_PLAYERS():
										showPlayer = 0
						thisPlayer = gc.getPlayer(showPlayer).getCivilizationDescription(0)
						if self.bAllowCheats:
								CyInterface().addMessage(self.iPAE_ShowMessagePlayerHumanID, True, 3, CyTranslator().getText("TXT_KEY_MESSAGE_PAE_CIV_TURN", (thisPlayer, "")), None, 2, None, ColorTypes(14), 0, 0, False, False)
						else:
								iThisTeam = gc.getPlayer(showPlayer).getTeam()
								if gc.getTeam(iThisTeam).isHasMet(pPlayer.getTeam()):
										CyInterface().addMessage(self.iPAE_ShowMessagePlayerHumanID, True, 3, CyTranslator().getText("TXT_KEY_MESSAGE_PAE_CIV_TURN", (thisPlayer, "")), None, 2, None, ColorTypes(14), 0, 0, False, False)
								else:
										CyInterface().addMessage(self.iPAE_ShowMessagePlayerHumanID, True, 3, CyTranslator().getText("TXT_KEY_MESSAGE_PAE_CIV_TURN2", ("",)), None, 2, None, ColorTypes(14), 0, 0, False, False)

		def onEndTurnReady(self, argsList):
				# iGameTurn = argsList[0]
				return

		def onFirstContact(self, argsList):
				'Contact'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iTeamX, iHasMetTeamY = argsList

				# Szenarien
				sScenarioName = L.sScenarioName
				if sScenarioName == "WegDerGoten":
						WegDerGoten.onFirstContact(argsList)

				## PB Mod ##
				if CvUtil.isPBMod():
						if self.__LOG_CONTACT:
							CvUtil.pyPrint('Team %d has met Team %d' %(iTeamX, iHasMetTeamY))


						if gc.getGame().getActiveTeam() == iTeamX:
							inputClass = ScreenInput([NotifyCode.NOTIFY_CLICKED, 0, 0, 0, "",
													"ScoreRowPlus",
													False, False, False,
													-1, -1, -1,
													 1, -1, False])  # iData1, iData2, bOption

							main = CvScreensInterface.HandleInputMap[CvScreenEnums.MAIN_INTERFACE]
							main.handleInput(inputClass)
							CyInterface().setDirty(InterfaceDirtyBits.Score_DIRTY_BIT, False)
				## PB Mod ##

		def onCombatResult(self, argsList):
				'Combat Result'
				pWinner, pLoser = argsList
				iWinnerPlayer = pWinner.getOwner()
				iLoserPlayer = pLoser.getOwner()
				pWinnerPlayer = gc.getPlayer(iWinnerPlayer)
				pLoserPlayer = gc.getPlayer(iLoserPlayer)
				playerX = PyPlayer(iWinnerPlayer)
				iWinnerUnitType = pWinner.getUnitType()
				unitX = gc.getUnitInfo(iWinnerUnitType)
				playerY = PyPlayer(iLoserPlayer)
				iLoserUnitType = pLoser.getUnitType()
				unitY = gc.getUnitInfo(iLoserUnitType)
				pLoserPlot = pLoser.plot()
				pWinnerPlot = pWinner.plot()
				# PAE
				bUnitDone = False
				bWinnerIsDead = False
				bNavalUnit = pWinner.getDomainType() == DomainTypes.DOMAIN_SEA
				# PAE 7.23 PAE-Kampf: der Verteidiger ist vor dem toedlichen Treffer geflohen und lebt mit seinen TP
				bLoserFled = pWinner.isMadeAttack() and pWinner.isDefenderFled()
				# PAE VII
				if pWinner.isMadeAttack(): pBattlePlot = pLoserPlot
				else: pBattlePlot = pWinnerPlot

				# PAE Debug Mark 4 begin
				if not bPAEDebugMark4:

					if bPAETimeCheck:
						start = time.clock()

					#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Loser "+pLoser.getName()+" "+str(pLoserPlot.getX())+"|"+str(pLoserPlot.getY()),1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

					#### ---- Anfang unabhaengige Ereignisse ---- ####
					bWinnerAnimal = (pWinner.getUnitAIType() == UnitAITypes.UNITAI_ANIMAL or
													 iWinnerUnitType in L.LUnitCanBeDomesticated or
													 iWinnerUnitType in L.LUnitWildAnimals or
													 iWinnerUnitType in L.LUnitWarAnimals)
					bLoserAnimal = (pLoser.getUnitAIType() == UnitAITypes.UNITAI_ANIMAL or
													iLoserUnitType in L.LUnitCanBeDomesticated or
													iLoserUnitType in L.LUnitWildAnimals or
													iLoserUnitType in L.LUnitWarAnimals)

					# Szenarien
					sScenarioName = L.sScenarioName
					if sScenarioName == "FirstPunicWar":
							FirstPunicWar.onCombatResult(pWinner, pLoser)
					# PAE 7.23 Todesereignisse nicht, wenn der Verlierer geflohen ist
					elif sScenarioName == "WegDerGoten" and not bLoserFled:
							bUnitDone = WegDerGoten.onCombatResult(pWinner, pLoser)
							if bUnitDone: return

					# ---- Blessed Units
					# Blessed promo only helps one time
					iPromo = gc.getInfoTypeForString("PROMOTION_BLESSED")
					if pWinner.isHasPromotion(iPromo):
							pWinner.setHasPromotion(iPromo, False)
					if pLoser.isHasPromotion(iPromo):
							pLoser.setHasPromotion(iPromo, False)

					# ---- Morale Units
					# Moral promo can disappear by 50%
					iPromo = gc.getInfoTypeForString("PROMOTION_MORALE")
					if pWinner.isHasPromotion(iPromo):
							if CvUtil.myRandom(2, "TakeAwayMoralPromoWinner") == 1:
									pWinner.setHasPromotion(iPromo, False)
					if pLoser.isHasPromotion(iPromo):
							if CvUtil.myRandom(2, "TakeAwayMoralPromoLoser") == 1:
									pLoser.setHasPromotion(iPromo, False)

					# --------- Feature - Seuche auf dem Schlachtfeld ----------------------
					# Wahrscheinlichkeit einer Seuche auf beiden Feldern
					# Ab 4 Einheiten
					# BTS Combat System: 1:33 (3%)
					# PAE Combat System: 1:50 (2%)
					if pBattlePlot.getNumUnits() > 3:
							feat_seuche = gc.getInfoTypeForString("FEATURE_SEUCHE")
							if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_PAE_COMBAT):
									iChance = 33
							else:
									iChance = 50
							iRand = CvUtil.myRandom(iChance, "Schlachtfeldseuche")
							if iRand == 1:
									#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Seuche "+pLoserPlot.getX()+"|"+pLoserPlot.getY(),1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
									if pWinnerPlot.getFeatureType() == -1 and not pWinnerPlot.isCity() and not pWinnerPlot.isWater():
											pWinnerPlot.setFeatureType(feat_seuche, 0)
									if pLoserPlot.getFeatureType() == -1 and not pLoserPlot.isCity() and not pLoserPlot.isWater():
											pLoserPlot.setFeatureType(feat_seuche, 0)

					# ------- Change Culture Percent on the Plots after a battle
					# Choose Plot and add 20% culture to the winner
					if not pBattlePlot.isWater() and iWinnerPlayer != gc.getBARBARIAN_PLAYER():
							iCulture = pBattlePlot.getCulture(iLoserPlayer)
							# only if the loser has culture on this plot, the winner gets culture points (eg. neutral area or 3rd civ area)
							if iCulture > 0 and not pBattlePlot.isCity() and not bWinnerAnimal and not bLoserAnimal:
									if iCulture > 9:
											Calc = iCulture/5
											iCalc = int(round(Calc, 0))
									else:
											iCalc = 1
									pBattlePlot.changeCulture(iWinnerPlayer, iCalc, 1)
									# ***TEST***
									#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Kulturveraenderung durch Kampf (Zeile 1922)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

					# Techboost for winning unit (when its technology is unknown)
					iTech = gc.getUnitInfo(iLoserUnitType).getPrereqAndTech()
					pWinnerTeam = gc.getTeam(pWinnerPlayer.getTeam())
					if not pWinnerTeam.isHasTech(iTech):
							#if pWinnerPlayer.canResearch(iTech, False):
							iCost = gc.getTechInfo(iTech).getResearchCost()
							iCost = iCost/10
							if iCost <= 1:
									iCost = 1
							else:
									iCost = iCost + CvUtil.myRandom(iCost, "Techboost")
							pWinnerTeam.changeResearchProgress(iTech, iCost, iWinnerPlayer)
							if pWinnerPlayer.isHuman():
									CyInterface().addMessage(iWinnerPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TECH_BY_UNIT", (gc.getTechInfo(iTech).getDescription(), iCost)), None, 2, None, ColorTypes(14), 0, 0, False, False)

					# Improvement destruction during battle / destroy imp
					iImprovement = pBattlePlot.getImprovementType()
					if iImprovement > -1 and not bWinnerAnimal and not bLoserAnimal and pLoser.isMilitaryHappiness():
							if iImprovement != gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS") and iImprovement != gc.getInfoTypeForString("IMPROVEMENT_GOODY_HUT"):
									iChance = 5  # 5%

									# Forts only 2%, except with catapults
									bFortress = False
									if iImprovement == gc.getInfoTypeForString("IMPROVEMENT_FORT") or iImprovement == gc.getInfoTypeForString("IMPROVEMENT_FORT2"):
											iChance = 2
											bFortress = True

											# Get attacking unit
											if pWinner.isAttacking():
													sUnitType = iWinnerUnitType
											else:
													sUnitType = iLoserUnitType

											if sUnitType in L.LBuildCatapults:
													iChance = 10

									# Chance calculation
									if CvUtil.myRandom(100, "IMPROVEMENT_DESTROYED_COMBAT") < iChance:
											# message to human winner or loser
											if pWinnerPlayer.isHuman():
													CyInterface().addMessage(iWinnerPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_IMPROVEMENT_DESTROYED_COMBAT", (gc.getImprovementInfo(iImprovement).getDescription(),)),
													"AS2D_DESTROY", 2, gc.getImprovementInfo(iImprovement).getButton(), ColorTypes(13), pBattlePlot.getX(), pBattlePlot.getY(), True, True)
											if pLoserPlayer.isHuman():
													CyInterface().addMessage(iLoserPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_IMPROVEMENT_DESTROYED_COMBAT", (gc.getImprovementInfo(iImprovement).getDescription(),)),
													"AS2D_DESTROY", 2, gc.getImprovementInfo(iImprovement).getButton(), ColorTypes(13), pBattlePlot.getX(), pBattlePlot.getY(), True, True)
											# message to human plot owner
											iPlotOwner = pBattlePlot.getOwner()
											if iPlotOwner != -1 and iPlotOwner != iWinnerPlayer and iPlotOwner != iLoserPlayer:
													if gc.getPlayer(iPlotOwner).isHuman():
															CyInterface().addMessage(iPlotOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_IMPROVEMENT_DESTROYED_COMBAT_PLOT_OWNER", (pWinnerPlayer.getName(), pLoserPlayer.getName(),
															gc.getImprovementInfo(iImprovement).getDescription())), "AS2D_DESTROY", 2, gc.getImprovementInfo(iImprovement).getButton(), ColorTypes(13), pBattlePlot.getX(), pBattlePlot.getY(), True, True)

											# Destroy improvement
											if bFortress:
													pBattlePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS"))
											elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_TOWN"):
													pBattlePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_VILLAGE"))
											elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_VILLAGE"):
													pBattlePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_HAMLET"))
											elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_HAMLET"):
													pBattlePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_COTTAGE"))
											elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_COTTAGE"):
													pBattlePlot.setImprovementType(gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS"))
											else:
													pBattlePlot.setImprovementType(-1)
					#### ---- Ende unabhaengige Ereignisse ---- ####

					#### ---- betrifft Winner ---- ####
					iPromoFuror1 = gc.getInfoTypeForString('PROMOTION_FUROR1')
					if pWinner.isHasPromotion(iPromoFuror1):
							iPromoFuror2 = gc.getInfoTypeForString('PROMOTION_FUROR2')
							iPromoFuror3 = gc.getInfoTypeForString('PROMOTION_FUROR3')
							# ------- Furor germanicus / teutonicus
							# 7.19.1: Chance haengt vom eigenen Schaden ab: Schaden x 3/2/1 / 10 (Furor I/II/III), unverletzt kein Risiko
							iWinnerST = pWinner.baseCombatStr()
							iLoserST = pLoser.baseCombatStr()
							# weak units without death calc (eg animal)
							# enemy units should be equal
							if iLoserST >= (iWinnerST / 5) * 4:
									iFactor = 3
									if pWinner.isHasPromotion(iPromoFuror3):
											iFactor = 1
									elif pWinner.isHasPromotion(iPromoFuror2):
											iFactor = 2

									if CvUtil.myRandom(100, "Furor") < pWinner.getDamage() * iFactor / 10:
											pWinner.kill(True, -1)
											bWinnerIsDead = True
											if pWinnerPlayer.isHuman():
													CyInterface().addMessage(iWinnerPlayer, True, 5,
																									 CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_FUROR_SUICIDE", (pWinner.getName(), 0)),
																									 None, 2, pWinner.getButton(), ColorTypes(7), pWinner.getX(), pWinner.getY(), True, True)
											# 7.19.1: auch der Verlierer erfaehrt, dass der Sieger gestorben ist
											if pLoserPlayer.isHuman():
													CyInterface().addMessage(iLoserPlayer, True, 5,
																									 CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_FUROR_SUICIDE_ENEMY", (pWinner.getName(), 0)),
																									 None, 2, pWinner.getButton(), ColorTypes(8), pWinner.getX(), pWinner.getY(), True, True)
					
					#### ---- Meldung für Auflösung Brander ---- ####
					iPromoBrander = gc.getInfoTypeForString("PROMOTION_BRANDER")
					if pWinner.isHasPromotion(iPromoBrander):
						if pWinnerPlayer.isHuman():
								CyInterface().addMessage(iWinnerPlayer, True, 5,
														 CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_BRANDER_SUICIDE", (pWinner.getName(), 0)),
														 None, 2, pWinner.getButton(), ColorTypes(7), pWinner.getX(), pWinner.getY(), True, True)
								

					# Einheiten, die Wälder niederbrennen können
					# PAE 7.16: Stadtbrand
					if pWinner.getUnitType() in L.LFireUnits or pLoser.getUnitType() in L.LFireUnits:

							pBurningPlot = pBattlePlot
							if pLoser.isMadeAttack():
									pBurningPlot = pWinnerPlot

							# Attack:
							if pWinner.getUnitType() in L.LFireUnits:
									# Forest: 20%
									if pBurningPlot.getFeatureType() in L.LForests:
											if CvUtil.myRandom(5, "WinnerUnitBurnsForest") == 1:
													pBurningPlot.setFeatureType(gc.getInfoTypeForString("FEATURE_FOREST_BURNT"), 0)
													pLoser.getGroup().setActivityType(-1)  # to reload the map!
									# City: Stadtbrand
									elif pBurningPlot.isCity():
											pBurningPlot.getPlotCity().setNumRealBuilding(gc.getInfoTypeForString("BUILDING_FIRE"), 1)
											#pLoser.getGroup().setActivityType(-1)  # to reload the map!

							# Defense: Falls auch der Gegner Feuer unterm Hintern hat
							if pLoser.getUnitType() in L.LFireUnits:
									if pWinnerPlot.getFeatureType() in L.LForests:
											if CvUtil.myRandom(5, "LoserUnitBurnsForest") == 1:
													pWinnerPlot.setFeatureType(gc.getInfoTypeForString("FEATURE_FOREST_BURNT"), 0)
													pWinner.getGroup().setActivityType(-1)  # to reload the map!

							# Angreifende brennende Schweine killen
							if pWinner.getUnitType() == gc.getInfoTypeForString("UNIT_BURNING_PIGS"):
									# Parallele zu isSuicide() im SDK direkt nach dieser Funktion:
									# pWinner.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
									pWinner.kill(True, -1)  # RAMK_CTD
									# Weil bSuicide in XML scheinbar so funktioniert, dass auf jeden Fall der Gegner stirbt (was ich nicht will)
									bWinnerIsDead = True

					# Promotions for winner (Combat Stufen, Terrain Promos, City Promos)
					if not bWinnerIsDead and gc.getUnitInfo(pLoser.getUnitType()).getCombat() > 0 and not pLoser.isOnlyDefensive():
							bDone = False
							if pWinner.isMilitaryHappiness() or pWinner.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_NAVAL"):
									bDone = PAE_Unit.doAutomatedRanking(pWinner, pLoser)

							# ------- Unit gets certain promotion PAE V Beta 2 Patch 7
							if not bDone and pLoser.getUnitCombatType() != -1 and not bNavalUnit and not bWinnerAnimal and not (bLoserAnimal and pLoser.isOnlyDefensive()):
									if pWinner.isMadeAttack() and pWinnerPlayer.isTurnActive():
											bUnitDone = PAE_Unit.doUnitGetsPromo(pWinner, pLoser, pLoserPlot, True, bLoserAnimal)
									else:
											bUnitDone = PAE_Unit.doUnitGetsPromo(pWinner, pLoser, pWinnerPlot, False, bLoserAnimal)
							# damit es unten wieder weiter geht
							bUnitDone = False

					# Auto Formation Flight
					#iFormation = gc.getInfoTypeForString("PROMOTION_FORM_WHITEFLAG")
					# if not pWinner.isHasPromotion(iFormation):
					#  if pWinner.getDamage() >= 80: pWinner.setHasPromotion(iFormation, True)

					#### ---- betrifft Loser ---- ####
					# ------- Loser Unit Elephant makes 20% collateral damage to friendly units
					# ------- PAE VII: max 4 units (iCollateralDamageMaxUnits of War Elephants)
					if iLoserUnitType == gc.getInfoTypeForString("UNIT_WAR_ELEPHANT"):
							iDamagedUnits = 0
							iRange = pLoserPlot.getNumUnits()
							for iLoopUnit in range(iRange):
									pLoopUnit = pLoserPlot.getUnit(iLoopUnit)
									# PAE 7.23 der geflohene Elefant trampelt nicht auf sich selbst
									if bLoserFled and pLoopUnit.getID() == pLoser.getID() and pLoopUnit.getOwner() == iLoserPlayer:
											continue
									if pLoopUnit.getDamage() + 20 < 100:
											pLoopUnit.changeDamage(20, False)
											iDamagedUnits += 1
									if iDamagedUnits > 3: break
							if pWinnerPlayer.isHuman():
									CyInterface().addMessage(iWinnerPlayer, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_ELEPHANT_DAMAGE_1", (unitY.getDescription(), 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
							if pLoserPlayer.isHuman():
									CyInterface().addMessage(iLoserPlayer, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_ELEPHANT_DAMAGE_2", (unitY.getDescription(), 0)), None, 2, None, ColorTypes(7), 0, 0, False, False)

					# Angst Promo
					if not bWinnerIsDead and not bNavalUnit and not bWinnerAnimal and not bLoserAnimal:
							if pWinner.getUnitCombatType() in L.LAngstUnits or pLoser.getUnitCombatType() in L.LAngstUnits:
									PAE_Unit.doCheckAngst(pWinner, pLoser)

					# AI: Unit Formations
					if not pLoserPlayer.isHuman():
							if pLoserPlot.getNumUnits() > 4:
									PAE_Unit.doAIPlotFormations(pLoserPlot, iLoserPlayer)

					# Einheit soll alles ausladen, wenn besiegt   #pie
					# Geht nicht, leider wird zuerst das Cargo und dann die Einheit gekillt! Schade!
					#if pLoser.getDomainType() == DomainTypes.DOMAIN_LAND and pLoser.hasCargo(): pLoser.doCommand(CommandTypes.COMMAND_UNLOAD_ALL,0,0)

					if bLoserFled:
							# PAE 7.23 geflohen: kein Treibgut, keine Beute, kein Einfangen
							pass
					elif bNavalUnit:
							# ua. Treibgut erstellen
							bUnitDone = PAE_Unit.doNavalOnCombatResult(pWinner, pLoser, bWinnerIsDead)
							# pLoser could be invalid if jumped away -> some cases of bUnitDone
					elif not bWinnerIsDead:
							# ---- LAND: Player can earn gold by winning a battle
							# Flunky: but dead warriors don't take loot
							if not bLoserAnimal:
									iCost = unitY.getProductionCost()
									if iCost > 0:
											iGold = int(iCost / 10)
											if iGold > 1:
													iGold = CvUtil.myRandom(iGold, "LandeinheitenKillMoney")
													pWinnerPlayer.changeGold(iGold)
													if iGold > 0:
															if pWinnerPlayer.isHuman():
																	CyInterface().addMessage(iWinnerPlayer, True, 10, CyTranslator().getText("TXT_KEY_MONEY_UNIT_KILLED", ("", iGold)), None, 2, None, ColorTypes(8), 0, 0, False, False)
											# ***TEST***
											#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Gold durch Einheitensieg (Zeile 1711)",iGold)), None, 2, None, ColorTypes(10), 0, 0, False, False)

							# ------- Certain animals can be captured, when domestication has been researched
							# ------- Bestimmte Tiere koennen eingefangen werden, wenn Domestizier-Tech erforscht wurde
							# ------- Esel via XML (weil schon so früh verfügbar: TECH_FENCE)
							elif iLoserUnitType in L.LUnitCanBeDomesticated:
									iTech = -1
									if iLoserUnitType == gc.getInfoTypeForString("UNIT_HORSE"):
											iTech = gc.getInfoTypeForString("TECH_PFERDEZUCHT")
									elif iLoserUnitType == gc.getInfoTypeForString("UNIT_CAMEL"):
											iTech = gc.getInfoTypeForString("TECH_KAMELZUCHT")
									elif iLoserUnitType == gc.getInfoTypeForString("UNIT_ELEFANT"):
											iTech = gc.getInfoTypeForString("TECH_ELEFANTENZUCHT")
									#elif iLoserUnitType == gc.getInfoTypeForString("UNIT_ESEL"):
									#		iTech = gc.getInfoTypeForString("TECH_FENCES")

									if iTech != -1:
											iThisTeam = pWinnerPlayer.getTeam()
											if gc.getTeam(iThisTeam).isHasTech(iTech):
												iNewUnitX = pWinner.getX()
												iNewUnitY = pWinner.getY()
												bCapture = False
												if not pWinnerPlot.isWater(): bCapture = True
												elif pLoserPlot.getNumUnits() == 1:
													bCapture = True
													iNewUnitX = pLoser.getX()
													iNewUnitY = pLoser.getY()

												if bCapture:
													bUnitDone = True
													# Create a new unit
													NewUnit = pWinnerPlayer.initUnit(iLoserUnitType, iNewUnitX, iNewUnitY, UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
													# PAE 7.24 gefangene Einheit behaelt ihre Bewegung, darf aber nicht angreifen
													NewUnit.setMadeAttack(True)
													if pWinnerPlayer.isHuman():
															CyInterface().addMessage(iWinnerPlayer, True, 5, CyTranslator().getText("TXT_KEY_UNIT_EROBERT", (unitY.getDescription(), 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
					# ----- Ende Loser Unit (not captured)

					bUnitFlucht = False
					bCityRenegade = False
					bUnitRenegades = False
					pLoserFlucht = None

					if not bUnitDone:
							if bWinnerIsDead or pWinner.isDead():
									iWinnerDamage = 100
							else:
									iWinnerDamage = pWinner.getDamage()
							# pLoser tries to flee if pLoser is not being domesticated and pLoser is not Treibgut
							# Generals Formation (PROMOTION_FORM_LEADER_POSITION)
							# PAE 7.23 das SDK hat schon gewuerfelt, geflohen = gleiche Einheit, sonst keine zweite Flucht
							# neue Einheit nur noch fuer Verlierer, die nicht verteidigen koennen und daher nicht im SDK wuerfeln
							if bLoserFled:
									bUnitFlucht = True
									if PAE_Unit.doFled(pLoser, pWinner, iWinnerDamage):
											pLoserFlucht = pLoser
							elif not pLoser.canDefend(pLoserPlot):
									bUnitFlucht, pLoserFlucht = PAE_Unit.flee(pLoser, pWinner, iWinnerDamage)
							# PAE 7.24 Handelsschiff wirft Treibgut ab, 1 bei Flucht, 2 wenn besiegt
							if bNavalUnit:
									PAE_Unit.doTradeShipFlotsam(pWinner, pLoser, bUnitFlucht and pLoserFlucht is not None)
							if bUnitFlucht and pLoserFlucht is not None:
									PAE_Unit.doUnitGetsPromo(pLoserFlucht, pWinner, pLoserPlot, False, bWinnerAnimal)
									# 7.20: kein Abzug am XP-Limit gegen Barbaren oder Tiere, dort gab der Kampf 0 XP
									if pWinner.getExperience() < pLoser.maxXPValue():
											pWinner.changeExperience(-1, -1, 0, 0, 0) # Gewinner soll um 1 XP weniger bekommen als normal
							# PAE 7.23 geflohen ohne Fluchtfeld: Einheit ist schon geloescht
							elif not bLoserFled:
									# Feature: Wenn die Generalseinheit stirbt, ist in jeder Stadt Civil War! (GG Great General dies)
									# Richtet sich nach der Anzahl der lebenden Generals
									# PAE V: Einheiten im Stack bekommen Mercenary-Promo (je nach Anzahl an Generals im Stack)
									PAE_Unit.doDyingGeneral(pLoser, iWinnerPlayer)

									# ------- Rebell takes over slaves if capturing
									if iLoserUnitType == gc.getInfoTypeForString("UNIT_SLAVE") and iWinnerPlayer == gc.getBARBARIAN_PLAYER() and not bWinnerAnimal:
											barbPlayer = gc.getPlayer(gc.getBARBARIAN_PLAYER())
											iNumUnits = pLoserPlot.getNumUnits()
											for _ in range(iNumUnits):
													iUnitType = PAE_Barbaren.getPartisan(pLoser)
													NewUnit = barbPlayer.initUnit(iUnitType, pWinner.getX(), pWinner.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
													NewUnit.finishMoves()
											if pLoserPlayer.isHuman():
													CyInterface().addMessage(iLoserPlayer, True, 5, CyTranslator().getText("TXT_KEY_MESSAGE_CAPTURED_SLAVES", ("", 0)), None, 2,
																									 "Art/Interface/Buttons/Units/button_rebell.dds", ColorTypes(7), pLoserPlot.getX(), pLoserPlot.getY(), True, True)

													# ***TEST***
													#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Rebell holt sich Bausklaven zu sich (Zeile 1947)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
									if not bWinnerIsDead:

											# ------- Diese Features betreffen nur attackierende Einheiten (keine defensiven)
											if pWinner.isMadeAttack() and not bWinnerAnimal and pWinner.getUnitAIType() != UnitAITypes.UNITAI_EXPLORE:

													# pWinner may get bonus experience etc, if pLoser is not being domesticated and pLoser is not Treibgut
													# ------- Feature 1: Generalseinheiten bekommen +1XP, wenn im selben Stack eine angreifende Einheit siegt (10%)
													# ------- Feature 2: Eine Generalseinheit bekommt HERO Promotion wenn eine Einheit einen General oder einen Held besiegt.
													# ------------------ Ist kein General im Stack bekommt die Promotion die Gewinner-Unit
													# ------------------ Und Gewinner bekommt additional +3 XP
													iPromoHero = gc.getInfoTypeForString("PROMOTION_HERO")
													iPromoLeader = gc.getInfoTypeForString("PROMOTION_LEADER")
													bPromoHero = False
													bPromoHeroDone = False
													# PAE 6.15 only hero when defeating great general
													if pLoser.isHasPromotion(iPromoLeader):
															bPromoHero = True
															# Hero und +3 XP
															bPromoHeroDone = PAE_Unit.doUnitGetsHero(pWinner, pLoser)
													elif pLoser.isHasPromotion(iPromoHero):
															bPromoHero = True
													# Sea Monsters 08.06.2026
													elif iLoserUnitType in L.LUnitSeaMonstersHero:
															bPromoHero = True
															pWinner.setHasPromotion(gc.getInfoTypeForString("PROMOTION_ANGST_SEA"), False)
															bPromoHeroDone = PAE_Unit.doUnitGetsHero(pWinner, pLoser)
													# for each general who accompanies the stack: +1 XP
													# one general gets the hero promo, if not possessing
													PAE_Unit.getExperienceForLeader(pWinner, pLoser, bPromoHero and not bPromoHeroDone)

													# Eine Einheit mit Mercenary-Promo kann diese verlieren
													PAE_Unit.removeMercenaryPromo(pWinner)

											# end if pWinner.isMadeAttack

											if bLoserAnimal:
													# Held Promo + 3 XP wenn Stier (Ur) oder Tier mit mehr als 3 Level erlegt wird
													# nur wenn Einheit nicht schon ein Held ist
													# und wenn Combat ST Sieger < als Combat ST vom Gegner
													PAE_Unit.doHunterHero(pWinner, pLoser)

													# Ab Tech Jagd (Hunting) bringen Tiere Essen in nahegelegene Stadt (ausgenommen Kriegshunde)
													if iLoserUnitType not in L.LUnitWarAnimals:
															PAE_Unit.huntingResult(pLoser, pWinner)
											else:
													# Ab Tech Kriegerethos bekommen Sieger + XP
													iTech = gc.getInfoTypeForString("TECH_KRIEGERETHOS")
													pWinnerTeam = gc.getTeam(pWinnerPlayer.getTeam())
													if pWinnerTeam.isHasTech(iTech):
															iXP = 1
															if pWinnerPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_AGGRESSIVE")) or pWinnerPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_EROBERER")):
																	iXP = 2
															pWinner.changeExperience(iXP, -1, 0, 0, 0)

													# Unit ranks / Unit Rang Promo
													if pLoser.isMilitaryHappiness() and pLoser.getUnitAIType() != UnitAITypes.UNITAI_EXPLORE:
															# PAE Feature 3: Unit Rang Promos
															if pWinner.isMadeAttack() or CvUtil.myRandom(2, "Rank of a defending unit") == 1:
																	PAE_Unit.doRankPromo(pWinner)

													# ---- Script DATAs in Units
													PAE_Mercenaries.startMercTorture(pLoser, iWinnerPlayer)

											# PAE 7.15: Seeungeheuer
											if iLoserUnitType in L.LUnitSeaMonsters and pLoser.isDead():
													PAE_Unit.doRankPromo(pWinner)

									# Stadtverteidigung
									if pLoserPlot.isCity():
											pCity = pLoserPlot.getPlotCity()
											if pCity.getOwner() == iLoserPlayer:
													# AI
													if not pLoserPlayer.isHuman():
															# PAE V ab Patch 3: Einheiten mobilisieren
															# PAE 6.6 nur wenn die Angreifer doppelt so stark sind wie die Verteidiger
															if pWinnerPlot.getNumUnits() >= pLoserPlot.getNumUnits() * 2:
																	PAE_Unit.doMobiliseFortifiedArmy(pCity)

													# ------ ueberlaufende Stadt - City renegades - renegade city
													# PAE 7.23 auch ohne Schleifen-Option, dann nur ohne Schleifen-Button im Popup
													# nicht bei captureable units erlauben, da sie sonst bei renegade gecaptured wird und dann die ID zum killen weg ist (CtD)
													# PAE 7.23 nur bei gefallenen Verteidigern, wehrlose Einheiten loescht sonst der Rebell in der uebergelaufenen Stadt (CtD)
													if pLoser.getCaptureUnitType(gc.getPlayer(iWinnerPlayer).getCivilizationType()) == UnitTypes.NO_UNIT and pLoser.canDefend(pLoserPlot):
															# pLoser wird nicht angetastet
															#CvUtil.pyPrint('EventManager 2951: Unit %s, ID: %d' % (pLoser.getName(),pLoser.getID()))
															bCityRenegade = PAE_City.doRenegadeOnCombatResult(pLoser, pCity, iWinnerPlayer)

									if not bCityRenegade:
											bUnitRenegades = PAE_Unit.renegade(pWinner, pLoser)

											# LOSER: Mounted -> Melee or Horse
											# Nur wenn die Einheit nicht desertiert hat: bUnitRenegades
											if not bUnitRenegades and pLoser.getUnitCombatType() in [gc.getInfoTypeForString("UNITCOMBAT_MOUNTED"), gc.getInfoTypeForString("UNITCOMBAT_CHARIOT")]:
													PAE_Unit.doLoserLoseHorse(pLoser, iWinnerPlayer)

									# PAE 7.13: Beast and Men-Eater / Biest und Menschenverschlinger
									if bWinnerAnimal:
										iPromo2 = gc.getInfoTypeForString("PROMOTION_BEAST2")
										if not pWinner.isHasPromotion(iPromo2) and CvUtil.myRandom(2, "Animal gets a beast (promo)") == 1:
											iPromo1 = gc.getInfoTypeForString("PROMOTION_BEAST")
											if not pWinner.isHasPromotion(iPromo1):
												pWinner.setHasPromotion(iPromo1, True)
											else:
												pWinner.setHasPromotion(iPromo2, True)

					if bPAETimeCheck:
						print("Dauer (onCombatResult), iWinnerPlayer: %d, iLoserPlayer: %d" % (iWinnerPlayer,iLoserPlayer), time.clock() - start)

				# PAE Debug Mark 4 end

				if not self.__LOG_COMBAT:
						return
				# BTS Original
				# if playerX and playerX and unitX and playerY:
				#  CvUtil.pyPrint('Player %d Civilization %s Unit %s has defeated Player %d Civilization %s Unit %s'
				#    %(playerX.getID(), playerX.getCivilizationName(), unitX.getDescription(),
				#    playerY.getID(), playerY.getCivilizationName(), unitY.getDescription()))
				# PAE Spezielle Logs wegen versteckten Einheiten (zB Piraten)
				if unitX and playerX and unitY and playerY:
						if pWinner.getInvisibleType() != -1 and pLoser.getInvisibleType() != -1:
								CvUtil.pyPrint('Hidden Unit %s has defeated hidden Unit %s' % (unitX.getDescription(), unitY.getDescription()))
						elif pWinner.getInvisibleType() != -1:
								CvUtil.pyPrint('Hidden Unit %s has defeated Player %d Civilization %s Unit %s'
								 % (unitX.getDescription(), playerY.getID(), playerY.getCivilizationName(), unitY.getDescription()))
						elif pLoser.getInvisibleType() != -1:
								CvUtil.pyPrint('Player %d Civilization %s Unit %s has defeated hidden Unit %s'
								 % (playerX.getID(), playerX.getCivilizationName(), unitX.getDescription(), unitY.getDescription()))
						else:
								CvUtil.pyPrint('Player %d Civilization %s Unit %s has defeated Player %d Civilization %s Unit %s'
								 % (playerX.getID(), playerX.getCivilizationName(), unitX.getDescription(),
									playerY.getID(), playerY.getCivilizationName(), unitY.getDescription()))

		def onCombatLogCalc(self, argsList):
				'Combat Result'
				genericArgs = argsList[0][0]
				cdAttacker = genericArgs[0]
				cdDefender = genericArgs[1]
				iCombatOdds = genericArgs[2]
				CvUtil.combatMessageBuilder(cdAttacker, cdDefender, iCombatOdds)

		def onCombatLogHit(self, argsList):
				'Combat Message'
				# global gCombatMessages, gCombatLog
				genericArgs = argsList[0][0]
				cdAttacker = genericArgs[0]
				cdDefender = genericArgs[1]
				iIsAttacker = genericArgs[2]
				iDamage = genericArgs[3]

				# BTS Original
				if cdDefender.eOwner == cdDefender.eVisualOwner:
						szDefenderName = gc.getPlayer(cdDefender.eOwner).getNameKey()
				else:
						szDefenderName = localText.getText("TXT_KEY_TRAIT_PLAYER_UNKNOWN", ())
				if cdAttacker.eOwner == cdAttacker.eVisualOwner:
						szAttackerName = gc.getPlayer(cdAttacker.eOwner).getNameKey()
				else:
						szAttackerName = localText.getText("TXT_KEY_TRAIT_PLAYER_UNKNOWN", ())

				if iIsAttacker == 0:
						combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_HIT", (szDefenderName, cdDefender.sUnitName, iDamage, cdDefender.iCurrHitPoints, cdDefender.iMaxHitPoints))
						CyInterface().addCombatMessage(cdAttacker.eOwner, combatMessage)
						CyInterface().addCombatMessage(cdDefender.eOwner, combatMessage)
						if cdDefender.iCurrHitPoints <= 0:
								combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_DEFEATED", (szAttackerName, cdAttacker.sUnitName, szDefenderName, cdDefender.sUnitName))
								CyInterface().addCombatMessage(cdAttacker.eOwner, combatMessage)
								CyInterface().addCombatMessage(cdDefender.eOwner, combatMessage)
				elif iIsAttacker == 1:
						combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_HIT", (szAttackerName, cdAttacker.sUnitName, iDamage, cdAttacker.iCurrHitPoints, cdAttacker.iMaxHitPoints))
						CyInterface().addCombatMessage(cdAttacker.eOwner, combatMessage)
						CyInterface().addCombatMessage(cdDefender.eOwner, combatMessage)
						if cdAttacker.iCurrHitPoints <= 0:
								combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_DEFEATED", (szDefenderName, cdDefender.sUnitName, szAttackerName, cdAttacker.sUnitName))
								CyInterface().addCombatMessage(cdAttacker.eOwner, combatMessage)
								CyInterface().addCombatMessage(cdDefender.eOwner, combatMessage)

				# TODO: only if not hidden nationality
				# PAE Wegen Bekanntgabe der Piraten im Log wird hier auskommentiert!
				# if (iIsAttacker == 0):
				#  combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_HIT", (gc.getPlayer(cdDefender.eOwner).getNameKey(), cdDefender.sUnitName, iDamage, cdDefender.iCurrHitPoints, cdDefender.iMaxHitPoints))
				#  CyInterface().addCombatMessage(cdAttacker.eOwner,combatMessage)
				#  CyInterface().addCombatMessage(cdDefender.eOwner,combatMessage)
				#  if (cdDefender.iCurrHitPoints <= 0):
				#    combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_DEFEATED", (gc.getPlayer(cdAttacker.eOwner).getNameKey(), cdAttacker.sUnitName, gc.getPlayer(cdDefender.eOwner).getNameKey(), cdDefender.sUnitName))
				#    CyInterface().addCombatMessage(cdAttacker.eOwner,combatMessage)
				#    CyInterface().addCombatMessage(cdDefender.eOwner,combatMessage)
				# elif (iIsAttacker == 1):
				#  combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_HIT", (gc.getPlayer(cdAttacker.eOwner).getNameKey(), cdAttacker.sUnitName, iDamage, cdAttacker.iCurrHitPoints, cdAttacker.iMaxHitPoints))
				#  CyInterface().addCombatMessage(cdAttacker.eOwner,combatMessage)
				#  CyInterface().addCombatMessage(cdDefender.eOwner,combatMessage)
				#  if (cdAttacker.iCurrHitPoints <= 0):
				#    combatMessage = localText.getText("TXT_KEY_COMBAT_MESSAGE_DEFEATED", (gc.getPlayer(cdDefender.eOwner).getNameKey(), cdDefender.sUnitName, gc.getPlayer(cdAttacker.eOwner).getNameKey(), cdAttacker.sUnitName))
				#    CyInterface().addCombatMessage(cdAttacker.eOwner,combatMessage)
				#    CyInterface().addCombatMessage(cdDefender.eOwner,combatMessage)

		def onImprovementBuilt(self, argsList):
				'Improvement Built'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iImprovement, iX, iY = argsList

				if iImprovement in (-1, gc.getInfoTypeForString("IMPROVEMENT_GOODY_HUT"), gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS")):
						return

				pPlot = gc.getMap().plot(iX, iY)
				# PAE: Weiler: Dichter Wald -> Wald, Gemeinde -> Wald weg
				if iImprovement == gc.getInfoTypeForString("IMPROVEMENT_HAMLET") or iImprovement == gc.getInfoTypeForString("IMPROVEMENT_VILLAGE"):
						if pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_DICHTERWALD"):
								pPlot.setFeatureType(gc.getInfoTypeForString("FEATURE_FOREST"), 1)
				elif iImprovement == gc.getInfoTypeForString("IMPROVEMENT_TOWN"):
						pPlot = gc.getMap().plot(iX, iY)
						if pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_FOREST") or \
										pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_DICHTERWALD") or \
										pPlot.getFeatureType() == gc.getInfoTypeForString("FEATURE_JUNGLE"):
								pPlot.setFeatureType(-1, 0)

				# PAE 6.15: Automatischer Trampelpfad bis zur Entdeckung der normalen Strasse (TECH_THE_WHEEL2)
				if bAutomatischePfade:
						iOwner = pPlot.getOwner()
						PAE_Trade.setPath2City(iOwner, pPlot)


				if not self.__LOG_IMPROVEMENT:
						return
				CvUtil.pyPrint('Improvement %s was built at %d, %d' % (PyInfo.ImprovementInfo(iImprovement).getDescription(), iX, iY))

		def onImprovementDestroyed(self, argsList):
				'Improvement Destroyed'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iImprovement, iOwner, iX, iY = argsList

				if iImprovement in (-1, gc.getInfoTypeForString("IMPROVEMENT_GOODY_HUT"), gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS")):
						return

				if not self.__LOG_IMPROVEMENT:
						return
				CvUtil.pyPrint('Improvement %s was Destroyed at %d, %d' % (PyInfo.ImprovementInfo(iImprovement).getDescription(), iX, iY))

		def onRouteBuilt(self, argsList):
				'Route Built'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iRoute, iX, iY = argsList
				if not self.__LOG_IMPROVEMENT:
						return
				CvUtil.pyPrint('Route %s was built at %d, %d' % (gc.getRouteInfo(iRoute).getDescription(), iX, iY))

		def onPlotRevealed(self, argsList):
				'Plot Revealed'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				# pPlot = argsList[0]
				# iTeam = argsList[1]

		def onPlotFeatureRemoved(self, argsList):
				'Plot Revealed'
				# pPlot = argsList[0]
				# iFeatureType = argsList[1]
				# pCity = argsList[2]  # This can be null
				return

		def onPlotPicked(self, argsList):
				'Plot Picked'
				pPlot = argsList[0]
				CvUtil.pyPrint('Plot was picked at %d, %d' % (pPlot.getX(), pPlot.getY()))

		def onNukeExplosion(self, argsList):
				'Nuke Explosion'
				pPlot, pNukeUnit = argsList
				CvUtil.pyPrint('Nuke detonated at %d, %d' % (pPlot.getX(), pPlot.getY()))

		def onGotoPlotSet(self, argsList):
				'Nuke Explosion'
				pPlot, iPlayer = argsList

		# global
		def onBuildingBuilt(self, argsList):
				'Building Completed'
				pCity, iBuildingType = argsList
				iPlayer = pCity.getOwner()
				pPlayer = gc.getPlayer(iPlayer)

				# PAE Debug Mark 5 begin
				if not bPAEDebugMark5:

					if bPAETimeCheck:
						start = time.clock()

					#    #If this is a wonder...
					#    if not gc.getGame().isGameMultiPlayer() and gc.getPlayer(pCity.getOwner()).isHuman() and isWorldWonderClass(gc.getBuildingInfo(iBuildingType).getBuildingClassType()):
					if pPlayer.isHuman() and gc.getBuildingInfo(iBuildingType).getMovieDefineTag() != "NONE":
							## Platy WorldBuilder ##
							if not CyGame().GetWorldBuilderMode():
									bShowMovie = True

									# PAE: Bronzeschmiede nur 1x zeigen
									if iBuildingType == gc.getInfoTypeForString("BUILDING_SCHMIEDE_BRONZE") and pPlayer.getBuildingClassCount(gc.getInfoTypeForString("BUILDINGCLASS_SCHMIEDE_BRONZE")) > 1:
											bShowMovie = False
									# PAE: Waffenschmiede nur 1x zeigen
									if iBuildingType == gc.getInfoTypeForString("BUILDING_FORGE_WEAPONS") and pPlayer.getBuildingClassCount(gc.getInfoTypeForString("BUILDINGCLASS_FORGE_WEAPONS")) > 1:
											bShowMovie = False
									# PAE: Eisenschmiede nur 1x zeigen
									if iBuildingType == gc.getInfoTypeForString("BUILDING_GUSS_IRON") and pPlayer.getBuildingClassCount(gc.getInfoTypeForString("BUILDINGCLASS_GUSS_IRON")) > 1:
											bShowMovie = False

									# Wunderfilm abspielen
									if bShowMovie:
											popupInfo = CyPopupInfo()
											popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
											popupInfo.setData1(iBuildingType)
											popupInfo.setData2(pCity.getID())
											popupInfo.setData3(0)
											popupInfo.setText(u"showWonderMovie")
											popupInfo.addPopup(iPlayer)

					# Kolonie / Provinz ----------
					# Wenn der Palast neu erbaut wird
					if iBuildingType == gc.getInfoTypeForString("BUILDING_PALACE"):
							iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
							pCity.setNumRealBuilding(iBuilding, 0)
							iBuilding = gc.getInfoTypeForString("BUILDING_PRAEFECTUR")
							pCity.setNumRealBuilding(iBuilding, 0)
							# ***TEST***
							#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Palast erbaut (Zeile 2206)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

					# PAE 7.19.1: Provinzpalast neu gebaut -> alte Statthalter-Werte loeschen
					# (bleiben in der Stadt gespeichert, wenn der Palast entfernt, verkauft, zerstoert oder die Stadt erobert wurde)
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_PROVINZPALAST"):
							iBuildingClass = gc.getBuildingInfo(iBuildingType).getBuildingClassType()
							for iCommerce in (CommerceTypes.COMMERCE_RESEARCH, CommerceTypes.COMMERCE_CULTURE, CommerceTypes.COMMERCE_GOLD, CommerceTypes.COMMERCE_ESPIONAGE):
									pCity.setBuildingCommerceChange(iBuildingClass, iCommerce, 0)
							pCity.setBuildingYieldChange(iBuildingClass, YieldTypes.YIELD_PRODUCTION, 0)
							pCity.setBuildingYieldChange(iBuildingClass, YieldTypes.YIELD_COMMERCE, 0)
							pCity.setBuildingHappyChange(iBuildingClass, 0)
							pCity.setBuildingHealthChange(iBuildingClass, 0)

					# Kanalisation -> Suempfe werden rund um der Stadt entfernt (Sumpf/Swamps)
					# Oder Deich, Damm
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_SANITATION"):
							PAE_City.removeSwamp(pCity, "TXT_KEY_MESSAGE_SANITATION_BUILT")
					# elif iBuildingType == gc.getInfoTypeForString("BUILDING_LEVEE"):
					#    PAE_City.removeSwamp(pCity, "TXT_KEY_MESSAGE_LEVEE_BUILT")
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_LEVEE2"):
							PAE_City.removeSwamp(pCity, "TXT_KEY_MESSAGE_LEVEE2_BUILT")

					# Warft (ein Huegel entsteht)
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_WARFT"):
							pPlot = pCity.plot()
							pPlot.setPlotType(PlotTypes.PLOT_HILLS, True, True)

					# Wonder: Tower of Babel => increasing Sympathy for all well-known AIs by +4
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_BABEL"):
							pPlayer = gc.getPlayer(iPlayer)
							iRange = gc.getMAX_PLAYERS()
							for iSecondPlayer in range(iRange):
									pSecondPlayer = gc.getPlayer(iSecondPlayer)
									iSecTeam = pSecondPlayer.getTeam()
									if gc.getTeam(iSecTeam).isHasMet(pPlayer.getTeam()):
											pSecondPlayer.AI_changeAttitudeExtra(iPlayer, +4)

					# Gobekli Tepe: +2 Pop
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_GOBEKLI_TEPE"):
							pCity.changePopulation(2)
							PAE_City.doCheckCityState(pCity)

					# Wonder: 10 Gebote => adds 1 prophet and 10 jewish cities
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_10GEBOTE"):
							pPlayer = gc.getPlayer(pCity.getOwner())
							iUnitType = gc.getInfoTypeForString("UNIT_PROPHET")
							NewUnit = pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_PROPHET, DirectionTypes.DIRECTION_SOUTH)
							NewUnit.setName("Moses")

							# converts up to 10 local cities to judaism (PAE V Patch 4)
							iReligion = gc.getInfoTypeForString("RELIGION_JUDAISM")
							Cities = []
							(loopCity, pIter) = pPlayer.firstCity(False)
							while loopCity:
									if not loopCity.isNone() and loopCity.getOwner() == pPlayer.getID():  # only valid cities
											if not loopCity.isHasReligion(iReligion):
													Cities.append(loopCity)
									(loopCity, pIter) = pPlayer.nextCity(pIter, False)
							a = 10
							iCities = len(Cities)
							iAnz = min(iCities, a)
							while iCities > 0 and a > 0:
									iRand = CvUtil.myRandom(iCities, "10Gebote")
									Cities[iRand].setHasReligion(iReligion, 1, 1, 0)
									Cities.pop(iRand)
									a -= 1
									iCities -= 1

							CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_10GEBOTE", (iAnz,)), None, 2, None, ColorTypes(14), 0, 0, False, False)

							#iUnitType = gc.getInfoTypeForString("UNIT_JEWISH_MISSIONARY")
							#Names = ["Sarah","Abraham","Isaak","Jakob","Pinchas","Aaron","Miriam","Josua","Bileam","Jesaja"]
							# for i in range(10):
							#  NewUnit = pPlayer.initUnit(iUnitType, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_MISSIONARY, DirectionTypes.DIRECTION_SOUTH)
							#  NewUnit.setName(Names[i])

					# Palisade rodet ein Waldstück
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_PALISADE"):
							LForests = [
									gc.getInfoTypeForString("FEATURE_JUNGLE"),
									gc.getInfoTypeForString("FEATURE_FOREST"),
									gc.getInfoTypeForString("FEATURE_DICHTERWALD")
							]
							LImprovements = [
									gc.getInfoTypeForString("IMPROVEMENT_CAMP"),
									gc.getInfoTypeForString("IMPROVEMENT_LUMBER_CAMP")
							]
							prio1 = []
							prio2 = []
							iRange = 2
							iX = pCity.getX()
							iY = pCity.getY()
							for i in range(-iRange, iRange+1):
									for j in range(-iRange, iRange+1):
											loopPlot = plotXY(iX, iY, i, j)
											if loopPlot is not None and not loopPlot.isNone():
													if loopPlot.getFeatureType() in LForests:
															if loopPlot.getImprovementType() in LImprovements:
																	prio2.append(loopPlot)
															else:
																	prio1.append(loopPlot)
																	
							if len(prio1) or len(prio2):
									if len(prio1):
											iRand = CvUtil.myRandom(len(prio1), "onBuildingBuilt: Palisade removes a forest without camp")
											loopPlot = prio1[iRand]
									else:
											iRand = CvUtil.myRandom(len(prio2), "onBuildingBuilt: Palisade removes a forest with camp")
											loopPlot = prio2[iRand]
											loopPlot.setImprovementType(-1)

									loopPlot.setFeatureType(-1,0)

									if pPlayer.isHuman() and iPlayer == gc.getGame().getActivePlayer():
											CyInterface().addMessage(iPlayer, True, 20, CyTranslator().getText("TXT_KEY_BUILDING_PALISADE_BUILT_INFO", ("", )),
											"AS2D_CHOP_WOOD", 2, ",Art/Interface/Buttons/Builds/BuildChopDown.dds,Art/Interface/Buttons/Actions_Builds_LeaderHeads_Specialists_Atlas.dds,7,8",
											ColorTypes(7), loopPlot.getX(), loopPlot.getY(), True, True)

					# 7.23: Geblaeseofen ersetzt Windofen, Schmiede ersetzt Geblaeseofen und Windofen
					elif iBuildingType == L.BUILDING_BLASEBALG:
						pCity.setNumRealBuilding(L.BUILDING_WINDOFEN, 0)
					elif iBuildingType == L.BUILDING_FORGE:
						pCity.setNumRealBuilding(L.BUILDING_BLASEBALG, 0)
						pCity.setNumRealBuilding(L.BUILDING_WINDOFEN, 0)

					# PAE 7.17
					elif iBuildingType == gc.getInfoTypeForString("BUILDING_BAUSCHUTT"):
						pCity.setNumRealBuilding(iBuildingType, 0)
						pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_CITY_RUINS"), 0)

					# 7.19.2 Wunder wieder aufbauen
					elif iBuildingType == L.BUILDING_REPAIR_WONDER:
						pCity.setNumRealBuilding(iBuildingType, 0)
						PAE_Disasters.doRepairWonder(pCity)


					PAE_Cultivation.doBuildingCultivate(pCity, iBuildingType)

					# Szenarien
					sScenarioName = L.sScenarioName
					if sScenarioName == "WegDerGoten":
							WegDerGoten.onBuildingBuilt(pCity, iPlayer, iBuildingType)

					if bPAETimeCheck:
						print("Dauer (onBuildingBuilt), iPlayer: %d, iBuildingType: %d" % (iPlayer,iBuildingType), time.clock() - start)

				# PAE Debug Mark 5 end

				CvAdvisorUtils.buildingBuiltFeats(pCity, iBuildingType)

				if not self.__LOG_BUILDING:
						return
				CvUtil.pyPrint('%s was finished by Player %d Civilization %s' % (PyInfo.BuildingInfo(iBuildingType).getDescription(), iPlayer, pPlayer.getCivilizationDescription(0)))

		def onProjectBuilt(self, argsList):
				'Project Completed'
				pCity, iProjectType = argsList
				# game = gc.getGame()
				if gc.getPlayer(pCity.getOwner()).isHuman():
						## Platy WorldBuilder ##
						if not CyGame().GetWorldBuilderMode():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
								popupInfo.setData1(iProjectType)
								popupInfo.setData2(pCity.getID())
								popupInfo.setData3(2)
								popupInfo.setText(u"showWonderMovie")
								popupInfo.addPopup(pCity.getOwner())

				# Project : Seidenstrasse
				if iProjectType == gc.getInfoTypeForString("PROJECT_SILKROAD"):
						iPlayer = pCity.getOwner()
						pPlayer = gc.getPlayer(iPlayer)

						# Erschaffer bekommt Caravan units 23.04.2020
						iX = pCity.getX()
						iY = pCity.getY()
						iTradeX = iX + 30
						iTradeY = iY + 30

						# Check, ob die Stadt im Umkreis Wüste hat (09.10.2025)
						iTerrDesert = gc.getInfoTypeForString("TERRAIN_DESERT")
						iRange = 5
						bDesert = False
						for i in range(-iRange, iRange+1):
								for j in range(-iRange, iRange+1):
										loopPlot = plotXY(iX, iY, i, j)
										if loopPlot is not None and not loopPlot.isNone():
												if not loopPlot.isPeak() and not loopPlot.isWater():
														if loopPlot.getTerrainType() == iTerrDesert:
																bDesert = True
																break
								if bDesert: break
						if bDesert:
								iUnit = gc.getInfoTypeForString("UNIT_CARAVAN")
								szText = CyTranslator().getText("TXT_KEY_POPUP_PROJECT_SEIDENSTRASSE", ())
						else:
								iUnit = gc.getInfoTypeForString("UNIT_TRADE_MERCHANT")
								szText = CyTranslator().getText("TXT_KEY_POPUP_PROJECT_SEIDENSTRASSE2", ())

						lBonusgut = [
								gc.getInfoTypeForString("BONUS_MYRRHE"),
								gc.getInfoTypeForString("BONUS_GEMS"),
								gc.getInfoTypeForString("BONUS_SILK")
						]
						for eBonus in lBonusgut:
								pNewUnit = pPlayer.initUnit(iUnit, iX, iY, UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTHWEST)
								CvUtil.addScriptData(pNewUnit, "b", eBonus)
								CvUtil.addScriptData(pNewUnit, "originCiv", iPlayer)
								CvUtil.addScriptData(pNewUnit, "x", iTradeX)
								CvUtil.addScriptData(pNewUnit, "y", iTradeY)
						if pPlayer.isHuman():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(szText)
								popupInfo.addPopup(iPlayer)

						# Add Trade Route to city 26.01.2013
						pCity.changeExtraTradeRoutes(1)
				else:
						# PopUp: description of the project
						if len(gc.getProjectInfo(iProjectType).getStrategy()) > 0:
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
								popupInfo.setText(gc.getProjectInfo(iProjectType).getStrategy())
								popupInfo.addPopup(pCity.getOwner())

				# Project : Panhellenion
				# Alle Städte bekommen den Hellenismus Kult (inkl. Vasallen)
				if iProjectType == gc.getInfoTypeForString("PROJECT_PANHELLENISM"):
						PAE_City.doPanhellenismus(pCity.getOwner())

		# geht diese Funktion NUR bei HI ?!
		def onSelectionGroupPushMission(self, argsList):
				'selection group mission'
				eOwner = argsList[0]
				eMission = argsList[1]
				# iNumUnits = argsList[2]
				listUnitIds = argsList[3]
				pPlayer = gc.getPlayer(eOwner)

				# Handel (nur Meldung mit der gewonnenen Geldsumme)
				if eMission == MissionTypes.MISSION_TRADE:
						pUnit = pPlayer.getUnit(listUnitIds[0])
						pPlot = pUnit.plot()
						pCity = pPlot.getPlotCity()
						if pUnit.canMove():
								if pPlayer.isHuman():
										if eOwner == gc.getGame().getActivePlayer():
												CyAudioGame().Play2DSound("AS2D_COINS")
										iProfit = pUnit.getTradeGold(pPlot)
										CyInterface().addMessage(eOwner, True, 10, CyTranslator().getText("TXT_KEY_MISSION_AUTOMATE_MERCHANT_DONE", (pCity.getName(), iProfit)), None, 2, None, ColorTypes(10), 0, 0, False, False)

								# Normaler Handel - Handelsstrasse bauen: Chance 2%
								if CvUtil.myRandom(100, "Handelsstrasse bauen") < 2:
										scriptCityId = CvUtil.getScriptData(pUnit, ["c", "t"], -1)  # CityID
										# Ausgangsstadt kann verloren sein -> Hauptstadt; ohne Hauptstadt keine Handelsstrasse (plot() waere None)
										pSourceCity = pPlayer.getCapitalCity()
										if scriptCityId != -1 and not pPlayer.getCity(scriptCityId).isNone():
												pSourceCity = pPlayer.getCity(scriptCityId)
										pPlotTradeRoad = None
										if not pSourceCity.isNone():
												pPlotTradeRoad = PAE_Trade.getPlotTradingRoad(pSourceCity.plot(), pPlot)
										if pPlotTradeRoad is not None:
												pPlotTradeRoad.setRouteType(gc.getInfoTypeForString("ROUTE_TRADE_ROAD"))
												if pPlayer.isHuman():
														CyInterface().addMessage(eOwner, True, 10, CyTranslator().getText("TXT_KEY_TRADE_ROUTE_BUILT", (pPlayer.getName(), pPlayer.getCivilizationShortDescriptionKey(), pCity.getName(), pSourceCity.getName())),
															 "AS2D_WELOVEKING", 2, "Art/Terrain/Routes/handelsstrasse/button_handelsstrasse.dds", ColorTypes(10), pPlotTradeRoad.getX(), pPlotTradeRoad.getY(), True, True)

				# Fernangriff / Fernkampfkosten
				# Nur 1x Fernangriff danach nur bewegen => GlobalDefines RANGED_ATTACKS_USE_MOVES=0
				elif eMission == MissionTypes.MISSION_RANGE_ATTACK:
						lUnits = []
						for i in listUnitIds:
								pLoopUnit = pPlayer.getUnit(i)
								if pLoopUnit.isRanged() and pLoopUnit.canMove():
										# Liste fuer Kosten
										if pLoopUnit.canAttack():
												lUnits.append(pLoopUnit)

										# Nicht fuer Plaenklereinheiten
										if pLoopUnit.getUnitType() not in L.LUnitSkirmish and pLoopUnit.getUnitClassType() not in L.LClassSkirmish:
												if pLoopUnit.getGroup().hasMoved():
														pLoopUnit.finishMoves()

						# Fernangriff kostet nur der HI Gold
						if pPlayer.isHuman() and lUnits:
								if pPlayer.getCivilizationType() not in L.LFernangriffNoCosts:
										iGold = 0
										DFern = dict(L.DFernangriffCosts)

										# PAE 7.14: ab Bronzezeit
										if pPlayer.getCurrentEra() > 0:
											DFern[gc.getInfoTypeForString("UNITCLASS_HUNTER")] = 1
											DFern[gc.getInfoTypeForString("UNITCLASS_LIGHT_ARCHER")] = 1

										for unit in lUnits:
												iUnitType = unit.getUnitType()
												iUnitClass = unit.getUnitClassType()
												iUnitCombat = unit.getUnitCombatType()
												# PAE 7.24: getrennte Listen, Einheit vor Klasse vor Kampfart
												if iUnitType in L.DFernangriffCostsUnit:
														iGold += L.DFernangriffCostsUnit[iUnitType]
												elif iUnitClass in DFern:
														iGold += DFern[iUnitClass]
												elif iUnitCombat in L.DFernangriffCostsCombat:
														iGold += L.DFernangriffCostsCombat[iUnitCombat]
												else:
														iGold += 1

										if iGold > 0:
												pPlayer.changeGold(-iGold)
												CyInterface().addMessage(eOwner, True, 10, CyTranslator().getText("TXT_KEY_MISSION_RANGE_ATTACK_COSTS", (iGold,)), None, 2, None, ColorTypes(10), 0, 0, False, False)

						#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Ranged Attack - Owner",eOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# Wenn die Mission nicht ausgefuehrt werden soll
				# unit.getGroup().clearMissionQueue()

				#unit.getGroup().pushMission(MissionTypes.MISSION_SKIP, 0, 0, 0, False, False, MissionAITypes.NO_MISSIONAI, unit.plot(), unit)

				# funzt nix (auf jeden Fall bei KI nicht)
				# if eMission == MissionTypes.MISSION_BOMBARD:
				#   #CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Bombard - Owner",eOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				if not self.__LOG_PUSH_MISSION:
						return
				CvUtil.pyPrint("Selection Group pushed mission %d" % (eMission))

		def onUnitMove(self, argsList):
				'unit move'
				pPlot, pUnit, pOldPlot = argsList

				# PAE Debug mark 6 begin
				if not bPAEDebugMark6:

					if bPAETimeCheck:
						start = time.clock()

					#    if gc.getPlayer(pUnit.getOwner()).isHuman():
					#      CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("X",pPlot.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)
					#      CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Y",pPlot.getY())), None, 2, None, ColorTypes(10), 0, 0, False, False)

					# ----------- Flucht Promotion (Flight/Escape)
					if not pUnit.canMove() or pUnit.getDamage() < 70:
							pUnit.setHasPromotion(L.PROMOTION_FORM_FLIGHT, False)

					# ----------- Verletzte Schiffe / Seeeinheiten sollen langsamer werden, je verletzter sie sind
					# ----------- Beladene Schiffe sollen ebenfalls um 0.25 langsamer werden
					# ----------- Bewegung / Movement / Seewind / Fair wind
					if pUnit.getDomainType() == DomainTypes.DOMAIN_SEA:
							PAE_Unit.onUnitMoveOnSea(pUnit)

					# ------ Handelskarren ------------------------------------------ #
					if not pUnit.isBarbarian() and pUnit.getUnitType() in L.LTradeUnits:
							bTradeRouteActive = int(CvUtil.getScriptData(pUnit, ["autA", "t"], 0))
							if bTradeRouteActive and pPlot.isCity():
									# if gc.getPlayer(pUnit.getOwner()).isHuman() and pUnit.canMove():
									#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Check human trade unit in city",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
									PAE_Trade.doAutomateMerchant(pUnit)
									return

							if pUnit.getDomainType() == DomainTypes.DOMAIN_LAND:
									# Merchants can be robbed (on land only)
									if not PAE_Trade.doMerchantRobbery(pUnit, pPlot, pOldPlot):
											# PAE 7.11 Merchants can create paths on empty plots
											if not pPlot.isRoute() and not pPlot.isWater():
													if CvUtil.myRandom(33, "Pfad erstellen") == 1:
															pPlot.setRouteType(L.ROUTE_PATH)

					# Barbaren
					if pUnit.isBarbarian():

							if PAE_Barbaren.doOnUnitMove(pUnit, pPlot, pOldPlot):
									return

							# ------ Hunnen - Bewegung / Huns movement ------ #
							# verschachtelte ifs zwecks optimaler laufzeit
							if pPlot.getOwner() != pOldPlot.getOwner() and pPlot.getOwner() != -1:
									iPlayer = pPlot.getOwner()
									iHunType = L.UNIT_MONGOL_KESHIK
									if gc.getBARBARIAN_PLAYER() != iPlayer and pUnit.getUnitType() == iHunType:
											pUnit.finishMoves()
											if gc.getPlayer(iPlayer).getGold() > 100:

													# Human PopUp
													if gc.getPlayer(iPlayer).isHuman():
															popupInfo = CyPopupInfo()
															popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
															popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_HUNS", ()))
															popupInfo.setData1(iPlayer)
															popupInfo.setData2(pUnit.getID())
															popupInfo.setOnClickedPythonCallback("popupHunsPayment")  # EntryPoints/CvScreenInterface und CvGameUtils
															popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_HUNS_NO", ()), "")
															popupInfo.addPythonButton(CyTranslator().getText("TXT_KEY_POPUP_HUNS_YES", ()), "")
															popupInfo.addPopup(iPlayer)
													else:
															# AI
															# Bis zu 2 Einheit pro Hunne 100
															# Bis zu 3 Einheiten pro Hunne 50:50
															# Ab 3 Einheiten pro Hunne 0
															iPlayerUnits = 0
															iHunUnits = 0
															for i in range(7):
																	for j in range(7):
																			sPlot = gc.getMap().plot(pPlot.getX() + i - 3, pPlot.getY() + j - 3)
																			iRange = sPlot.getNumUnits()
																			for k in range(iRange):
																					if sPlot.getUnit(k).getOwner() == iPlayer and sPlot.getUnit(k).canAttack():
																							iPlayerUnits += 1
																					if sPlot.getUnit(k).isBarbarian() and sPlot.getUnit(k).getUnitType() == iHunType:
																							iHunUnits += 1

															if iPlayerUnits > iHunUnits * 3:
																	iRand = 0  # kein effekt
															elif iPlayerUnits > iHunUnits * 2:
																	iRand = CvUtil.myRandom(2, "Hunnen Schutzgeld")
																	if iRand < 1:
																			gc.getPlayer(iPlayer).changeGold(-100)
																			# COMMAND_DELETE can cause CtD if used in onUnitMove()
																			# pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
																			pUnit.kill(True, -1)
															else:
																	gc.getPlayer(iPlayer).changeGold(-100)
																	# COMMAND_DELETE can cause CtD if used in onUnitMove()
																	# pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
																	pUnit.kill(True, -1)

											elif gc.getPlayer(iPlayer).isHuman():
													CyInterface().addMessage(iPlayer, True, 5, CyTranslator().getText("TXT_KEY_POPUP_HUNS_NO_MONEY", ()), None, 2, pUnit.getButton(), ColorTypes(10), pPlot.getX(), pPlot.getY(), True, True)

					if pUnit is not None and not pUnit.isNone() and not pUnit.isDead() and not pUnit.isBarbarian():

							# In der Stadt
							if pPlot.isCity():
									pCity = pPlot.getPlotCity()

									# Unit can stop city revolt / unit city revolt
									iCivilWar = L.BUILDING_CIVIL_WAR
									if pCity.getOccupationTimer() > 1 or pCity.getNumRealBuilding(iCivilWar):
											if pUnit.movesLeft() >= 20:
													bRhetorik = pUnit.isHasPromotion(L.PROMOTION_RHETORIK)
													bGeneral = pUnit.isHasPromotion(L.PROMOTION_LEADER)
													bHero = pUnit.isHasPromotion(L.PROMOTION_HERO)
													bComes = ( pUnit.isHasPromotion(L.PROMOTION_PROTECTOR) or pUnit.isHasPromotion(L.PROMOTION_EXCUBITOR) )
													if pUnit.isMilitaryHappiness() and pCity.getOccupationTimer() > 2:
															# if pUnit.getOwner() == pCity.getOwner():  # -> allies can help ;)
															# if pPlot.getNumUnits() > pCity.getPopulation():
															# if PyInfo.UnitInfo(pUnit.getUnitType()).getMoves() == 1:
															# if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_CITY_GARRISON1")):
															pCity.changeOccupationTimer(-1)
													if bRhetorik or bHero or bComes:
															if pCity.getOccupationTimer(): pCity.setOccupationTimer(1)
															if pCity.getNumRealBuilding(iCivilWar):
																	PAE_City.logCivilWar(pCity, 1, "beendet, Grund: Held, Rhetoriker oder Leibwache zieht ein")
																	pCity.setNumRealBuilding(iCivilWar, 0)
													if bRhetorik or bHero or bComes or bGeneral:
															if gc.getPlayer(pUnit.getOwner()).isHuman():
																	popupInfo = CyPopupInfo()
																	popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
																	popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_HERO_MOVE_INTO_CITY_POPUP",("", )))
																	popupInfo.addPopup(pUnit.getOwner())
											# PAE 6.16: Einheit wird wegen dem Chaos/Bürgerkrieg in der Stadt gestoppt
											pUnit.finishMoves()

									# Keine Formationen in der Stadt (=> rausgegeben ab PAE V Patch 2, Formationen sind auf Stadtangriff/verteidigung angepasst)
									#PAE_Unit.doUnitFormation (pUnit, -1)

							# nicht in einer Stadt
							else:
									# AI Festungsformation
									iAnzahlFortifiedUnits = 2
									if not gc.getPlayer(pUnit.getOwner()).isHuman():
											iImp = pPlot.getImprovementType()

											# Bei einem Turm2 oder einer Festung1,2 oder einem Limeskastell
											if iImp in L.LImprFortShort:
													# Alle Formationen entfernen
													#PAE_Unit.doUnitFormation (pUnit, -1)

													# Plot soll der AI (Unit) oder niemandem zugewiesen sein
													if pPlot.getOwner() == pUnit.getOwner() or pPlot.getOwner() == -1:
															# Nur fuer Axt, Speer und Schwerteinheiten
															if pUnit.getUnitCombatType() in L.LMeleeCombats:
																	if PyInfo.UnitInfo(pUnit.getUnitType()).getMoves() == 1:
																			iPromo = L.PROMOTION_FORM_FORTRESS
																	else:
																			iPromo = L.PROMOTION_FORM_FORTRESS2
																	iRange = pPlot.getNumUnits()
																	iNum = 0
																	k = 0
																	for k in range(iRange):
																			if pPlot.getUnit(k).isHasPromotion(iPromo):
																					iNum += 1
																			if iNum > iAnzahlFortifiedUnits:
																					break
																	if iNum < iAnzahlFortifiedUnits:
																			PAE_Unit.doUnitFormation(pUnit, iPromo)
																			pUnit.getGroup().pushMission(MissionTypes.MISSION_FORTIFY, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)

															# Fort besetzen (763)
															# if pPlot.getOwner() == -1:
															#  iFortOwner = int(CvUtil.getScriptData(pPlot, ["p", "t"], pPlot.getOwner()))
															#  iPlayer = pUnit.getOwner()
															#  if iFortOwner != iPlayer:
															#    if iFortOwner == -1 or gc.getTeam(gc.getPlayer(iFortOwner).getTeam()).isAtWar(gc.getPlayer(iPlayer).getTeam()):
															#      CvUtil.addScriptData(pPlot, "p", iPlayer)
															#      pPlot.setCulture(iPlayer, 1, True)
															#      pPlot.setOwner(iPlayer)

									# Keine Formation in bestimmte Features
									#iFeat = pPlot.getFeatureType()
									# if iFeat > -1:
									#  if iFeat == gc.getInfoTypeForString("FEATURE_FOREST") or iFeat == gc.getInfoTypeForString("FEATURE_DICHTERWALD") or iFeat == gc.getInfoTypeForString("FEATURE_JUNGLE"):
									#    PAE_Unit.doUnitFormation (pUnit, -1)

									# 7.19.2 Handelsposten erobern: Kriegseinheit uebernimmt den Posten
									if pPlot.getImprovementType() == gc.getInfoTypeForString("IMPROVEMENT_HANDELSPOSTEN") and pUnit.canAttack():
											iPostOwner = int(CvUtil.getScriptData(pPlot, ["p"], -1))
											iUnitOwner = pUnit.getOwner()
											if iPostOwner != -1 and iPostOwner != iUnitOwner:
													if gc.getTeam(gc.getPlayer(iUnitOwner).getTeam()).isAtWar(gc.getPlayer(iPostOwner).getTeam()):
															pPlot.setCulture(iPostOwner, 0, False)
															CvUtil.addScriptData(pPlot, "p", iUnitOwner)
															pPlot.setCulture(iUnitOwner, 1, True)
															pPlot.setOwner(iUnitOwner)
															if gc.getPlayer(iPostOwner).isHuman():
																	CyInterface().addMessage(iPostOwner, True, 15, CyTranslator().getText("TXT_KEY_INFO_CLOSED_TRADEPOST", ("",)), "AS2D_UNIT_BUILD_UNIT", 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(7), pPlot.getX(), pPlot.getY(), True, True)

									# Cave entfernen
									iImprovement = pPlot.getImprovementType()
									if iImprovement == L.IMPROVEMENT_CAVE:
											pPlot.setImprovementType(-1)
											if gc.getPlayer(pUnit.getOwner()).isHuman():
													CyEngine().triggerEffect(L.EFFECT_PACK_UP, pPlot.getPoint())
									# Barbarenfestung
									elif iImprovement == L.IMPROVEMENT_BARBARENFORT:
											pPlot.setImprovementType(-1)
											if gc.getPlayer(pUnit.getOwner()).isHuman():
													CyEngine().triggerEffect(L.EFFECT_PACK_UP, pPlot.getPoint())
											gc.getPlayer(pUnit.getOwner()).initUnit(L.UNIT_GOLDKARREN, pPlot.getX(), pPlot.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)
											gc.getPlayer(pUnit.getOwner()).initUnit(L.UNIT_GOLDKARREN, pPlot.getX(), pPlot.getY(), UnitAITypes.NO_UNITAI, DirectionTypes.DIRECTION_SOUTH)

									# Great General Formation (PAE 6.9)
									if pUnit.isHasPromotion(L.PROMOTION_LEADER):
											if pPlot.getNumUnits() <= 1:
													pUnit.setHasPromotion(L.PROMOTION_FORM_LEADER_POSITION, False)

									# Windeffekt bei offener Tundra - sieht komisch aus
									# if pPlot.getFeatureType() == -1 and (pPlot.getTerrainType() == gc.getInfoTypeForString("TERRAIN_TUNDRA") or pPlot.getTerrainType() == gc.getInfoTypeForString("TERRAIN_SNOW")):
									#  if CvUtil.myRandom(5, "WindEffecOnTundraAndSnow") == 1:
									#    CyEngine().triggerEffect(gc.getInfoTypeForString("EFFECT_WIND_SWIRL"), pPlot.getPoint())

							########################################################
							# --------- Bombard - Feature ----------------------
							# Wird ein Fort mit Katapulten bombardiert, kann das Fort dadurch zerstoert werden: 10%
							#    iUnit1 = gc.getInfoTypeForString("UNIT_CATAPULT")
							#    iUnit2 = gc.getInfoTypeForString("UNIT_FIRE_CATAPULT")
							#    if pUnit.getUnitType() == iUnit1 or pUnit.getUnitType() == iUnit2:
							#      CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Test",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

							if not self.__LOG_MOVEMENT:
									return
							else:
									player = PyPlayer(pUnit.getOwner())
									unitInfo = PyInfo.UnitInfo(pUnit.getUnitType())
									if player and unitInfo:
											CvUtil.pyPrint('Player %d Civilization %s unit %s is moving to %d, %d'
											 % (player.getID(), player.getCivilizationName(), unitInfo.getDescription(), pUnit.getX(), pUnit.getY()))

					if bPAETimeCheck:
						print("Dauer (onUnitMove), iPlayer: %d, Unit: %s" % (pUnit.getOwner(),pUnit.getName()), time.clock() - start)

				# PAE Debug Mark 6 end

		def onUnitSetXY(self, argsList):
				'units xy coords set manually'
				pPlot, pUnit = argsList
				# player = PyPlayer(pUnit.getOwner())
				# unitInfo = PyInfo.UnitInfo(pUnit.getUnitType())
				if not self.__LOG_MOVEMENT:
						return

		def onUnitCreated(self, argsList):
				'Unit Completed'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
					return
				## Platy WorldBuilder ##
				# unit = argsList[0]
				# player = PyPlayer(unit.getOwner())
				if not self.__LOG_UNITBUILD:
					return

		# Global
		def onUnitBuilt(self, argsList):
				'Unit Completed'
				city = argsList[0]
				unit = argsList[1]
				iPlayer = city.getOwner()
				player = PyPlayer(iPlayer)
				pPlayer = gc.getPlayer(iPlayer)
				iUnitType = unit.getUnitType()

				# PAE Debug Mark 7 begin
				if not bPAEDebugMark7:

					if bPAETimeCheck:
						start = time.clock()

					# ++++ AI - Unit Built/Created
					if not pPlayer.isHuman():
						# PAE V: Pirate feature - disabled cause of possible OOS when too many active AI pirates
						# if unit.getDomainType() == gc.getInfoTypeForString("DOMAIN_SEA"):
						# PAE_Unit.convertToPirate(city, unit):

						# Stadtverteidiger
						iNum = 0
						if iUnitType in L.LBuildArchers or iUnitType in L.LBuildCatapults:
							pPlot = city.plot()
							iRange = pPlot.getNumUnits()
							for i in range(iRange):
								pLoopUnit = pPlot.getUnit(i)
								if pLoopUnit and not pLoopUnit.isNone():
									if pLoopUnit.getUnitType() == iUnitType and pLoopUnit.getOwner() == iPlayer:
										iNum += 1
							# UnitAIType 10 = UNITAI_CITY_DEFENSE
							if (iUnitType in L.LBuildArchers and iNum < 3 or iUnitType in L.LBuildCatapults and iNum < 2):
								unit.setUnitAIType(10)
						# Set offensive Formations
						else:
							PAE_Unit.doAIUnitFormations(unit, True, False, False)

						# Handicap: 0 (Settler) - 8 (Deity) ; 5 = King
						iHandicap = gc.getGame().getHandicapType()

						# 50% 2nd Settler for AI only as handicap bonus (Emperor, Immortal, Deity) - PAE 7.19.1
						if iHandicap > 5 and iUnitType == L.UNIT_SETTLER:
							if CvUtil.myRandom(2, "onUnitBuilt_AIGetsSecondSettler") == 1:
								CvUtil.spawnUnit(iUnitType, city.plot(), pPlayer)

						# Experienced units on higher handicap level (PAE V Patch 3)
						if iHandicap > 4:
							if unit.isMilitaryHappiness() or unit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_NAVAL"):
								unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT1"), True)
								if iHandicap > 5 and CvUtil.myRandom(3, "AIUnitPromoBonusHandicap6") == 1:
									unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT2"), True)
									if iHandicap > 6 and CvUtil.myRandom(2, "AIUnitPromoBonusHandicap7") == 1:
										unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT3"), True)
										if iHandicap > 7 and CvUtil.myRandom(2, "AIUnitPromoBonusHandicap8") == 1:
											unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_COMBAT4"), True)

					# Log Message (BTS)
					CvAdvisorUtils.unitBuiltFeats(city, unit)

					# ++++ Versorger / Supply Unit
					# if unit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_HEALER"):
					if unit.getUnitType() == gc.getInfoTypeForString("UNIT_SUPPLY_WAGON"):
						PAE_Unit.initSupply(unit)

					# ++++ Statthalter / Governor
					if unit.getUnitClassType() == gc.getInfoTypeForString("UNITCLASS_STATTHALTER"):
						PAE_Unit.initStatthalter(unit)

					# ++++ Auswanderer (Emigrants), die die Stadtbevoelkerung senken
					if unit.getUnitType() == gc.getInfoTypeForString("UNIT_EMIGRANT"):
						PAE_City.onEmigrantBuilt(city, unit)

					# ++++ Bronze-Feature / Wald roden / Waldrodung / Abholzung / Desertifizierung / betrifft nicht die Barbarenstaedte
					if not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_DEFORESTATION):
						if not pPlayer.isBarbarian() and not pPlayer.isMinorCiv():
							PAE_City.doDesertification(city, unit)

					# PAE V: Mercenary promotion
					if iPlayer != city.getOriginalOwner():
						if city.getPopulation() < 9:
							if city.plot().calculateCulturePercent(iPlayer) < 75:
								if unit.isMilitaryHappiness() or unit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_NAVAL"):
									unit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_MERCENARY"), True)

					# Ranked Units / Dienstgrade
					if pPlayer.getCivilizationType() in L.LRankUnitBuilt:
						PAE_Unit.doRankPromo(unit)

					# PAE Unit Auto Promotions
					if gc.getUnitInfo(iUnitType).getCombat() > 0:
						# Nicht für Schiffe (PAE 6.4)
						if unit.getDomainType() != DomainTypes.DOMAIN_SEA:
							#  if unit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_NAVAL"):
							#      if iUnitType != gc.getInfoTypeForString("UNIT_WORKBOAT"):
							#          PAE_Unit.doCityUnitPromotions4Ships(city, unit)
							# else:
							PAE_Unit.doCityUnitPromotions(city, unit)
							# PAE 7.24 kaempfende Statthalter nicht doppelt
							if unit.getUnitCombatType() in L.DManufakturen and unit.getUnitClassType() != gc.getInfoTypeForString("UNITCLASS_STATTHALTER"):
								iBuilding = L.DManufakturen[unit.getUnitCombatType()]
								if city.isHasBuilding(iBuilding):
									NewUnit = CvUtil.spawnUnit(iUnitType, city.plot(), pPlayer)
									PAE_Unit.copyPromotions(unit, NewUnit)
									# geht leider nicht:
									#NewUnit.getGroup().pushMission(MissionTypes.MISSION_MULTI_SELECT, unit.getGroupID(), unit.getGroupID(), -1, True, False, MissionAITypes.NO_MISSIONAI, NewUnit.plot(), NewUnit)

					# PAE unit costs some food from storage
					# AI disabled: PAE VI Patch 6.9
					if pPlayer.isHuman():
						PAE_Unit.doDecreaseFoodOnUnitBuilt(city, unit)

					# PAE 6.14: Religion: Einheiten verweigern Kriegsdienst - Religions PHASE 2
					PAE_Christen.doRefuseUnitBuilt(city, unit)

					if bPAETimeCheck:
						print("Dauer (onUnitBuilt), iPlayer: %d, Unit: %s" % (iPlayer,unit.getName()), time.clock() - start)

				# PAE Debug Mark 7 end

				if not self.__LOG_UNITBUILD:
						return
				CvUtil.pyPrint('%s was finished by Player %d Civilization %s' % (unit.getName(), player.getID(), player.getCivilizationName()))

		# nicht global?
		def onUnitKilled(self, argsList):
				'Unit Killed'
				unit, iAttacker = argsList

				player = PyPlayer(unit.getOwner())
				attacker = PyPlayer(iAttacker)

				if not self.__LOG_UNITKILLED:
						return
				CvUtil.pyPrint(u'Player %d Civilization %s Unit %s was killed by Player %d' % (player.getID(), player.getCivilizationName(), unit.getName(), attacker.getID()))

		def onUnitLost(self, argsList):
				'Unit Lost'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				if not self.__LOG_UNITLOST:
						return
				unit = argsList[0]
				player = PyPlayer(unit.getOwner())
				CvUtil.pyPrint('%s was lost by Player %d Civilization %s' % (PyInfo.UnitInfo(unit.getUnitType()).getDescription(), player.getID(), player.getCivilizationName()))

		def onUnitPromoted(self, argsList):
				'Unit Promoted'

				#CyInterface().setDirty(InterfaceDirtyBits.InfoPane_DIRTY_BIT, True)
				CyInterface().setDirty(InterfaceDirtyBits.PlotListButtons_DIRTY_BIT, True)

				if not self.__LOG_UNITPROMOTED:
						return
				pUnit, iPromotion = argsList
				player = PyPlayer(pUnit.getOwner())
				CvUtil.pyPrint('Unit Promotion Event: %s - %s' % (player.getCivilizationName(), pUnit.getName(),))

		def onUnitSelected(self, argsList):
				'Unit Selected'
				pUnit = argsList[0]

				#if pUnit.isBarbarian():
				#	CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",(pUnit.getName(),1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#	CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("X",pUnit.getX())), None, 2, None, ColorTypes(10), 0, 0, False, False)
				#	CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Y",pUnit.getY())), None, 2, None, ColorTypes(10), 0, 0, False, False)

				# if not gc.getPlayer(pUnit.getOwner()).isHuman():
				#if pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS")) or pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS2")):
				#		if pUnit.plot().getImprovementType() not in L.LImprFortShort:
				#				pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS"), False)
				#				pUnit.setHasPromotion(gc.getInfoTypeForString("PROMOTION_FORM_FORTRESS2"), False)
						# else:
						#  if pUnit.getOwner() == gc.getBARBARIAN_PLAYER() or not gc.getPlayer(pUnit.getOwner()).isHuman():
						#    pUnit.getGroup().pushMission(MissionTypes.MISSION_FORTIFY, 0, 0, 0, True, False, MissionAITypes.NO_MISSIONAI, pUnit.plot(), pUnit)

				if not self.__LOG_UNITSELECTED:
						return
				player = PyPlayer(pUnit.getOwner())
				CvUtil.pyPrint('%s was selected by Player %d Civilization %s' % (pUnit.getName(), player.getID(), player.getCivilizationName()))

		def onUnitRename(self, argsList):
				'Unit is renamed'
				pUnit = argsList[0]
				if pUnit.getOwner() == gc.getGame().getActivePlayer():
						self.__eventEditUnitNameBegin(pUnit)

		# global
		def onUnitPillage(self, argsList):
				'Unit pillages a plot'
				pUnit, iImprovement, iRoute, iOwner = argsList
				iPlotX = pUnit.getX()
				iPlotY = pUnit.getY()
				pPlot = pUnit.plot()
				iPlayer = pUnit.getOwner()

				# PAE Debug Mark 8 begin
				if not bPAEDebugMark8:

					if bPAETimeCheck:
						start = time.clock()

					if iImprovement > -1:
							# XP nur bei enemy plots, auch nicht in neutralem Gebiet (exploit)
							if pPlot.getOwner() != -1 and pPlot.getOwner() != iPlayer:
									pUnit.changeExperience(1, -1, 0, 0, 0)

							# Versorger aufladen / Supply Wagon recharge
							lHealer = []
							iRange = pPlot.getNumUnits()
							for iUnit in range(iRange):
									pLoopUnit = pPlot.getUnit(iUnit)
									if pLoopUnit.getOwner() == iPlayer:
											# if pLoopUnit.getUnitCombatType() == gc.getInfoTypeForString("UNITCOMBAT_HEALER"):
											if pLoopUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SUPPLY_WAGON"):
													lHealer.append(pLoopUnit)

							if lHealer:
									if iImprovement in L.DImprSupplyBonus:
											iSupplyChange = L.DImprSupplyBonus[iImprovement]
											for loopUnit in lHealer:
													if iSupplyChange <= 0:
															break
													iSupplyChange = PAE_Unit.fillSupply(loopUnit, iSupplyChange)

							# -----------------

							# Free promotion when pillaging: 10%
							if not pUnit.isHasPromotion(gc.getInfoTypeForString("PROMOTION_PILLAGE5")):
									if CvUtil.myRandom(10, "pillage_promo") < 1:
											for iPromo in L.LPromoPillage:
													if not pUnit.isHasPromotion(iPromo):
															pUnit.setHasPromotion(iPromo, True)
															if gc.getPlayer(iPlayer).isHuman():
																	CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_UNIT_GETS_PROMOTION", (pUnit.getName(), gc.getPromotionInfo(
																			iPromo).getDescription())), "AS2D_IF_LEVELUP", 2, gc.getPromotionInfo(iPromo).getButton(), ColorTypes(13), iPlotX, iPlotY, True, True)
															break

							# Feldsklaven und Minensklaven checken
							if iImprovement != gc.getInfoTypeForString("IMPROVEMENT_FISHING_BOATS"):
									PAE_Sklaven.doCheckSlavesAfterPillage(pUnit, pPlot)

							# Handelsposten: Plot-ScriptData leeren
							# 7.22: nur noch Handelsposten, Forts setzen p nicht mehr
							if iImprovement == gc.getInfoTypeForString("IMPROVEMENT_HANDELSPOSTEN"):
									CvUtil.removeScriptData(pPlot, "p")

							# 7.22: gepluenderte Stadtruine bringt einen Goldkarren
							if iImprovement == gc.getInfoTypeForString("IMPROVEMENT_CITY_RUINS"):
									CvUtil.spawnUnit(L.UNIT_GOLDKARREN, pPlot, gc.getPlayer(iPlayer))

							# Unit soll sich nachher nicht mehr fortbewegen koennen
							pUnit.finishMoves()

					if bPAETimeCheck:
						print("Dauer (onUnitPillage), iPlayer: %d, Unit: %s" % (iPlayer,pUnit.getName()), time.clock() - start)

				# PAE Debug Mark 8 end

				if not self.__LOG_UNITPILLAGE:
						return
				CvUtil.pyPrint("Player %d's %s pillaged improvement %d and route %d at plot at (%d, %d)" % (iOwner, pUnit.getName(), iImprovement, iRoute, iPlotX, iPlotY))

		def onUnitSpreadReligionAttempt(self, argsList):
				'Unit tries to spread religion to a city'
				pUnit, iReligion, bSuccess = argsList

		def onUnitGifted(self, argsList):
				'Unit is gifted from one player to another'
				pUnit, iGiftingPlayer, pPlotLocation = argsList

		def onUnitBuildImprovement(self, argsList):
				'Unit begins enacting a Build (building an Improvement or Route)'
				pUnit, iBuild, bFinished = argsList

				# Holzcamp entfernen, wenn Wald entfernt wurde
				if bFinished:
						if iBuild in L.LWoodRemovedByLumberCamp:
								pPlot = pUnit.plot()
								if pPlot.getImprovementType() == gc.getInfoTypeForString("IMPROVEMENT_LUMBER_CAMP"):
										pPlot.setImprovementType(-1)

						# Sklaven koennen bei einem Bauprojekt sterben / Slaves can die during an improvment construction
						if pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_SLAVE"):
								# Chance of unit dying 3%
								iRand = CvUtil.myRandom(33, "slave dying onBuildImprovement")
								if iRand == 1:
										iOwner = pUnit.getOwner()
										if gc.getPlayer(iOwner).isHuman():
												iRand = CvUtil.myRandom(10, "slave dying text")
												CyInterface().addMessage(iOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_DYING_SLAVES_"+str(iRand), (0, 0)),
																								 'AS2D_UNITCAPTURE', 2, 'Art/Interface/Buttons/Units/button_slave.dds', ColorTypes(7), pUnit.getX(), pUnit.getY(), True, True)
										# COMMAND_DELETE can cause CtD if used in onUnitBuildImprovement()
										# pUnit.doCommand(CommandTypes.COMMAND_DELETE, 1, 1)
										pUnit.kill(True, -1)  # RAMK_CTD
										# ***TEST***
										#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Sklave gestorben (Zeile 3766)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		def onGoodyReceived(self, argsList):
				'Goody received'
				iPlayer, pPlot, pUnit, iGoodyType = argsList
				if not self.__LOG_GOODYRECEIVED:
						return
				CvUtil.pyPrint('%s received a goody' % (gc.getPlayer(iPlayer).getCivilizationDescription(0)),)

		def onGreatPersonBorn(self, argsList):
				## Platy WorldBuilder ##
				# if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython: return
				## Platy WorldBuilder ##
				'Great Person Born'
				pUnit, iPlayer, pCity = argsList
				pPlayer = gc.getPlayer(iPlayer)
				if pUnit.isNone() or pCity.isNone():
						return

				#return
				# Names for Great Generals / Feldherrenliste
				if pUnit.getUnitType() == gc.getInfoTypeForString("UNIT_GREAT_GENERAL"): # and not (gc.getGame().isGameMultiPlayer() or gc.getGame().isGameMultiPlayer()):
						GG_Name = PAE_Unit.getGGName(pPlayer)
						if GG_Name != "":
								pUnit.setName(GG_Name)
								if pPlayer.isHuman():
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_GREAT_GENERAL_BORN", (GG_Name, pCity.getName())),
																		"NONE", 2, pUnit.getButton(), ColorTypes(11), pUnit.getX(), pUnit.getY(), True, True)

				if not self.__LOG_GREATPERSON:
						return
				CvUtil.pyPrint('A %s was born for %s in %s' % (pUnit.getName(), pPlayer.getCivilizationDescription(0), pCity.getName()))

		def onTechAcquired(self, argsList):
				'Tech Acquired'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iTechType, iTeam, iPlayer, bAnnounce = argsList
				# Note that iPlayer may be NULL (-1) and not a refer to a player object
				if iPlayer == -1:
						return
				# Hier gibts eigentlich nix für Barbaren
				if iPlayer == gc.getBARBARIAN_PLAYER():
						return

				pPlayer = gc.getPlayer(iPlayer)
				# Show tech splash when applicable
				if bAnnounce and not CyInterface().noTechSplash():
						if gc.getGame().isFinalInitialized() and not gc.getGame().GetWorldBuilderMode():
								# if not gc.getGame().isGameMultiPlayer() and iPlayer == gc.getGame().getActivePlayer():
								if pPlayer.isHuman():
										popupInfo = CyPopupInfo()
										popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
										popupInfo.setData1(iTechType)
										popupInfo.setText(u"showTechSplash")
										popupInfo.addPopup(iPlayer)

				# Trait Creative: Bei Alphabet in jede Stadt Trait-Gebaeude setzen
				if iTechType == gc.getInfoTypeForString("TECH_ALPHABET") and pPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")):
						iBuilding = gc.getInfoTypeForString("BUILDING_TRAIT_CREATIVE_LOCAL")
						# PAE VII: also for Team MP Games
						iTeam = pPlayer.getTeam()
						iRange = gc.getMAX_PLAYERS()
						for i in range(iRange):
							pOtherPlayer = gc.getPlayer(i)
							iOtherTeam = pOtherPlayer.getTeam()
							if iTeam == iOtherTeam and pOtherPlayer.hasTrait(gc.getInfoTypeForString("TRAIT_CREATIVE")):
								(loopCity, pIter) = pOtherPlayer.firstCity(False)
								while loopCity:
										if not loopCity.isNone() and loopCity.getOwner() == pOtherPlayer.getID(): # only valid cities
												loopCity.setNumRealBuilding(iBuilding, 1)
										(loopCity, pIter) = pOtherPlayer.nextCity(pIter, False)

				# freier Siedler fuer die KI ab Emperor
				if gc.getGame().getHandicapType() > 5 and not pPlayer.isHuman():
						PAE_City.doFreeTechSettler(iTechType, pPlayer)

				# Tech und freie Einheit / Free Unit (676)
				PAE_City.doFreeTechMissionary(iTechType, iPlayer)

				# PAE 7.11: Konzile/Synoden werden automatisch verbreitet
				if iTechType in L.LGlobalTechs:
					iRange = gc.getMAX_PLAYERS()
					for iPlayerX in range(iRange):
						if gc.getPlayer(iPlayerX).isAlive():
							pTeam = gc.getTeam(gc.getPlayer(iPlayerX).getTeam())
							pTeam.setHasTech(iTechType, 1, iPlayerX, 0, 1)

				# Palast bei Tech sofort setzen
				if iTechType == gc.getInfoTypeForString("TECH_LEADERSHIP"):
						if not pPlayer.isBarbarian():
								# PAE VII: also for Team MP Games
								iTeam = pPlayer.getTeam()
								iRange = gc.getMAX_PLAYERS()
								for i in range(iRange):
									pOtherPlayer = gc.getPlayer(i)
									iOtherTeam = pOtherPlayer.getTeam()
									if iTeam == iOtherTeam:
										pCity = pOtherPlayer.getCity(0)
										pCity.setNumRealBuilding(gc.getInfoTypeForString("BUILDING_PALACE"), 1)
										if i == gc.getGame().getActivePlayer():
												CyAudioGame().Play2DSound("AS2D_WELOVEKING")

				# PAE 7.11: Freie Einheiten bei endlos Tech
				elif iTechType == gc.getInfoTypeForString("TECH_CHRISTIANISIERUNG"):
					pCity = pPlayer.getCapitalCity()
					if not pCity.isNone():
						pPlayer.initUnit(gc.getInfoTypeForString("UNIT_BYZANTINE_CATAPHRACT"), pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)

				elif iTechType == gc.getInfoTypeForString("TECH_ISLAMISIERUNG"):
					pCity = pPlayer.getCapitalCity()
					if not pCity.isNone():
						pPlayer.initUnit(gc.getInfoTypeForString("UNIT_HORSEMAN_ISLAM_KALIF"), pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
				# ----------------------------


				# Heresy ---------------------
				# if iPlayer > -1 and iTechType == gc.getInfoTypeForString("TECH_HERESY"):

				# lCities = PyPlayer(iPlayer).getCityList()

				# iRangeCities = len(lCities)
				# for i in range(iRangeCities):
						# pCity = pPlayer.getCity(lCities[i].getID())

						# # Kulte
						# iReliHindu = gc.getInfoTypeForString("RELIGION_HINDUISM")
						# iCorpIndra = gc.getInfoTypeForString("CORPORATION_9")

						# iRange = gc.getNumCorporationInfos()
						# iRange2 = gc.getNumBuildingInfos()
						# for iCorp in range(iRange):
								# if pCity.isHasCorporation(iCorp):
								# if not ( iCorp == iCorpIndra and pCity.isHasReligion(iReliHindu) ):
										# for i in range(iRange2):
										# if pCity.getNumBuilding(i) > 0:
										# thisBuilding = gc.getBuildingInfo(i)
										# if thisBuilding.getPrereqCorporation() == iCorp or thisBuilding.getFoundsCorporation() == iCorp:
										# pCity.setNumRealBuilding(i,0)
										# pCity.setHasCorporation(iCorp, 0, 0, 0)

						# iRange = gc.getNumReligionInfos()
						# iRange2 = gc.getNumBuildingInfos()
						# for iReli in range(iRange):
								# if iReli not in L.LRelis:
								# if pCity.isHasReligion(iReli) and not pCity.isHolyCityByType(iReli):
										# for i in range(iRange2):
										# if pCity.getNumBuilding(i) > 0:
										# thisBuilding = gc.getBuildingInfo(i)
										# if thisBuilding.getPrereqReligion() == iReli or thisBuilding.getHolyCity() == iReli:
										# pCity.setNumRealBuilding(i,0)
										# pCity.setHasReligion(iReli, 0, 0, 0)

				# # Meldung (PopUp)
				# if gc.getPlayer(iPlayer).isHuman():
						# popupInfo = CyPopupInfo()
						# popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
						# popupInfo.setText(CyTranslator().getText("TXT_KEY_MESSAGE_HERESY_DARK_AGE_POPUP",("", )))
						# popupInfo.addPopup(iPlayer)
				# ---------------------------------------------------------

				if not self.__LOG_TECH:
						return
				CvUtil.pyPrint('%s was finished by Team %d' % (PyInfo.TechnologyInfo(iTechType).getDescription(), iTeam))

		def onTechSelected(self, argsList):
				'Tech Selected'
				iTechType, iPlayer = argsList
				if not self.__LOG_TECH:
						return
				CvUtil.pyPrint('%s was selected by Player %d' % (PyInfo.TechnologyInfo(iTechType).getDescription(), iPlayer))

		def onReligionFounded(self, argsList):
				'Religion Founded'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##

				iReligion, iFounder = argsList
				player = PyPlayer(iFounder)
				pCity = gc.getGame().getHolyCity(iReligion)
				iCityId = pCity.getID()

				# PAE
				#if gc.getGame().isFinalInitialized() and not gc.getGame().GetWorldBuilderMode():
				#		# PAE - capital gets Holy City for certain religions (PAE 6.14: Great Prophet can do it now)
				#		if iReligion in L.LRelisRemapCapital:
				#				pCapitalCity = gc.getPlayer(iFounder).getCapitalCity()
				#				if iFounder > -1 and pCapitalCity is not None:
				#						if iCityId != pCapitalCity.getID():
				#								pCity = gc.getGame().getHolyCity(iReligion)
				#								#pCity.setHasReligion(iReligion, 0, 0, 0)
				#								gc.getGame().setHolyCity(iReligion, pCapitalCity, 0)
				#								#pCity.setHasReligion(iReligion, 1, 0, 0)
				#								iCityId = pCapitalCity.getID()
				#								if gc.getPlayer(iFounder).isHuman():
				#										CyInterface().addMessage(iFounder, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_RELIGION_INTO_CAPITAL", ("",)), None, 2,
				#												gc.getReligionInfo(iReligion).getButton(), ColorTypes(13), pCapitalCity.getX(), pCapitalCity.getY(), True, True)

				# BTS
				if gc.getGame().isFinalInitialized() and not gc.getGame().GetWorldBuilderMode():
						if gc.getPlayer(iFounder).isHuman():
								popupInfo = CyPopupInfo()
								popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
								popupInfo.setData1(iReligion)
								popupInfo.setData2(iCityId)
								popupInfo.setData3(1)
								popupInfo.setText(u"showWonderMovie")
								popupInfo.addPopup(iFounder)

				if not self.__LOG_RELIGION:
						return
				CvUtil.pyPrint('Player %d Civilization %s has founded %s' % (iFounder, player.getCivilizationName(), gc.getReligionInfo(iReligion).getDescription()))

		def onReligionSpread(self, argsList):
				'Religion Has Spread to a City'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iReligion, iOwner, pSpreadCity = argsList
				player = PyPlayer(iOwner)
				if not self.__LOG_RELIGIONSPREAD:
						return
				CvUtil.pyPrint('%s has spread to Player %d Civilization %s city of %s'
				 % (gc.getReligionInfo(iReligion).getDescription(), iOwner, player.getCivilizationName(), pSpreadCity.getName()))

		def onReligionRemove(self, argsList):
				'Religion Has been removed from a City'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iReligion, iOwner, pRemoveCity = argsList
				player = PyPlayer(iOwner)
				if not self.__LOG_RELIGIONSPREAD:
						return
				CvUtil.pyPrint('%s has been removed from Player %d Civilization %s city of %s'
				 % (gc.getReligionInfo(iReligion).getDescription(), iOwner, player.getCivilizationName(), pRemoveCity.getName()))

		def onCorporationFounded(self, argsList):
				'Corporation Founded'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iCorporation, iFounder = argsList
				player = PyPlayer(iFounder)

				# Clear cult headquarter
				CyGame().clearHeadquarters(iCorporation)

				if not self.__LOG_RELIGION:
						return
				CvUtil.pyPrint('Player %d Civilization %s has founded %s'
				 % (iFounder, player.getCivilizationName(), gc.getCorporationInfo(iCorporation).getDescription()))

		def onCorporationSpread(self, argsList):
				'Corporation Has Spread to a City'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iCorporation, iOwner, pSpreadCity = argsList
				player = PyPlayer(iOwner)
				if not self.__LOG_RELIGIONSPREAD:
						return
				CvUtil.pyPrint('%s has spread to Player %d Civilization %s city of %s'
				 % (gc.getCorporationInfo(iCorporation).getDescription(), iOwner, player.getCivilizationName(), pSpreadCity.getName()))

		def onCorporationRemove(self, argsList):
				'Corporation Has been removed from a City'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iCorporation, iOwner, pRemoveCity = argsList
				player = PyPlayer(iOwner)
				if not self.__LOG_RELIGIONSPREAD:
						return
				CvUtil.pyPrint('%s has been removed from Player %d Civilization %s city of %s'
				 % (gc.getCorporationInfo(iCorporation).getDescription(), iOwner, player.getCivilizationName(), pRemoveCity.getName()))

		def onGoldenAge(self, argsList):
				'Golden Age'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iPlayer = argsList[0]
				player = PyPlayer(iPlayer)
				if not self.__LOG_GOLDENAGE:
						return
				CvUtil.pyPrint('Player %d Civilization %s has begun a golden age' % (iPlayer, player.getCivilizationName()))

		def onEndGoldenAge(self, argsList):
				'End Golden Age'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iPlayer = argsList[0]
				player = PyPlayer(iPlayer)
				if not self.__LOG_ENDGOLDENAGE:
						return
				CvUtil.pyPrint('Player %d Civilization %s golden age has ended' % (iPlayer, player.getCivilizationName()))

		def onChangeWar(self, argsList):
				'War Status Changes'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				bIsWar = argsList[0]
				iTeam = argsList[1]
				iRivalTeam = argsList[2]

				if bIsWar:
						strStatus = "declared war"
				else:
						strStatus = "declared peace"
				CvUtil.pyPrint('Team %d has %s on Team %d' % (iTeam, strStatus, iRivalTeam))

				# Szenarien
				sScenarioName = L.sScenarioName
				if sScenarioName == "WegDerGoten":
						WegDerGoten.onChangeWar(argsList)

		def onChat(self, argsList):
				'Chat Message Event'
				# chatMessage = "%s" % (argsList[0],)
				return

		def onSetPlayerAlive(self, argsList):
				'Set Player Alive Event'
				iPlayerID = argsList[0]
				bNewValue = argsList[1]
				CvUtil.pyPrint("Player %d's alive status set to: %d" % (iPlayerID, int(bNewValue)))

		def onPlayerChangeStateReligion(self, argsList):
				'Player changes his state religion'
				iPlayer, iNewReligion, iOldReligion = argsList

		def onPlayerGoldTrade(self, argsList):
				'Player Trades gold to another player'
				iFromPlayer, iToPlayer, iGoldAmount = argsList

		def onCityBuilt(self, argsList):
				'City Built'
				city = argsList[0]
				# set city name
				PAE_City.doCheckCityName(city)

				# edit city name
				if city.getOwner() == gc.getGame().getActivePlayer():
						## AI AutoPlay ##
						if CyGame().getAIAutoPlay() == 0 and not CyGame().GetWorldBuilderMode():
								self.__eventEditCityNameBegin(city, False)
				CvUtil.pyPrint('City Built Event: %s' % (city.getName()))

				# Kolonie / Provinz ----------
				# Stadt bekommt automatisch das Koloniegebaeude und Trait-Gebaeude
				PAE_City.doCheckCityState(city)
				PAE_City.doCheckTraitBuildings(city)
				PAE_City.doCheckGlobalTraitBuildings(city.getOwner())
				# ----------------------------

				# Setzt bei fortgeschrittenen Spielen den Palast
				PAE_City.doCheckCapital(city)

				# 7.24 Startgebaeude je nach erreichter Aera
				PAE_City.doFreeEraBuildings(city)

				# PAE VII
				iPlayer = city.getOwner()
				pPlayer = gc.getPlayer(iPlayer)
				iStateReligion = pPlayer.getStateReligion()
				if iStateReligion > -1:
						city.setHasReligion(iStateReligion, 1, 0, 0)

				sScenarioName = L.sScenarioName
				if sScenarioName == "WegDerGoten":
						WegDerGoten.onCityBuilt(city)

				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Neue Kolonie (Zeile 3041)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		def onCityRazed(self, argsList):
				'City Razed'
				city, iPlayer = argsList
				pPlayer = gc.getPlayer(iPlayer)
				#### Message - Wonder capturing ####
				if city.getNumWorldWonders() > 0:
						iRange = gc.getNumBuildingInfos()
						iRange2 = gc.getMAX_PLAYERS()
						for i in range(iRange):
								thisBuilding = gc.getBuildingInfo(i)
								if city.getNumBuilding(i) > 0:
										iBuildingClass = thisBuilding.getBuildingClassType()
										thisBuildingClass = gc.getBuildingClassInfo(iBuildingClass)
										if thisBuildingClass.getMaxGlobalInstances() == 1:
												iConquerTeam = pPlayer.getTeam()
												ConquerName = pPlayer.getName()
												WonderName = thisBuilding.getDescription()
												iX = city.getX()
												iY = city.getY()
												for iThisPlayer in range(iRange2):
														ThisPlayer = gc.getPlayer(iThisPlayer)
														iThisTeam = ThisPlayer.getTeam()
														ThisTeam = gc.getTeam(iThisTeam)
														if ThisTeam.isHasMet(iConquerTeam) and ThisPlayer.isHuman():
																if iThisPlayer == iPlayer:
																		CyInterface().addMessage(iThisPlayer, False, 10, CyTranslator().getText("TXT_KEY_WONDER_RAZED_YOU", (ConquerName, WonderName)), '', 0, thisBuilding.getButton(), ColorTypes(7), iX, iY, True, True)
																else:
																		CyInterface().addMessage(iThisPlayer, False, 10, CyTranslator().getText("TXT_KEY_WONDER_RAZED", (ConquerName, WonderName)), '', 0, thisBuilding.getButton(), ColorTypes(7), iX, iY, True, True)

				# -- Owner auslesen
				iOwner = city.findHighestCulture()
				if iOwner == -1:
						iOwner = city.getOriginalOwner()
				pOwner = gc.getPlayer(iOwner)
				# - Slaves (iRand = City Population) + settled slaves and glads (Angesiedelte Sklaven und Gladiatoren erobern)
				iTechEnslavement = gc.getInfoTypeForString("TECH_ENSLAVEMENT")
				iThisTeam = pPlayer.getTeam()
				team = gc.getTeam(iThisTeam)
				if team.isHasTech(iTechEnslavement):
						iSlaves = city.getPopulation()
						for _ in range(iSlaves):
								CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_SLAVE"),  city.plot(), pPlayer)

						if pPlayer.isHuman():
								if iSlaves == 1:
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_1", (0, 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
								else:
										CyInterface().addMessage(iPlayer, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_2", (iSlaves, 0)), None, 2, None, ColorTypes(8), 0, 0, False, False)
						elif pOwner.isHuman():
								if iSlaves == 1:
										CyInterface().addMessage(iOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_3", (city.getName(), 0)), None, 2, None, ColorTypes(7), 0, 0, False, False)
								else:
										CyInterface().addMessage(iOwner, True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_SLAVES_4", (city.getName(), iSlaves)), None, 2, None, ColorTypes(7), 0, 0, False, False)

				# Deportation von Einwohnern und Versorgungskarren
				PAE_City.doDeportation(city, iPlayer, iOwner)

				PAE_City.getCityMissionar(city, iPlayer)

				if pOwner.isAlive():
						# - Nearest city revolts
						if iOwner > -1 and iOwner != iPlayer:
								PAE_City.doNextCityRevolt(city.getX(), city.getY(), iOwner, iPlayer)

						# --- Partisans!
						#    if city.canConscript():
						# Seek Plots
						rebelPlotArray = []
						PartisanPlot1 = []
						PartisanPlot2 = []
						iX = city.getX()
						iY = city.getY()
						for iI in range(DirectionTypes.NUM_DIRECTION_TYPES):
								loopPlot = plotDirection(iX, iY, DirectionTypes(iI))
								if loopPlot is not None and not loopPlot.isNone() and not loopPlot.isUnit():
										if not loopPlot.isWater() and not loopPlot.isImpassable() and not loopPlot.isCity():
												if loopPlot.isHills():
														PartisanPlot1.append(loopPlot)
												else:
														PartisanPlot2.append(loopPlot)
						if PartisanPlot1:
								rebelPlotArray = PartisanPlot1
						else:
								rebelPlotArray = PartisanPlot2

						# Set Partisans
						if rebelPlotArray:
								eCiv = gc.getCivilizationInfo(pOwner.getCivilizationType())
								iUnit1 = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_SCHILDTRAEGER"))
								if iUnit1 == -1:
										iUnit1 = gc.getInfoTypeForString("UNIT_SCHILDTRAEGER")
								iUnit2 = eCiv.getCivilizationUnits(gc.getInfoTypeForString("UNITCLASS_AXEMAN"))
								if iUnit2 == -1:
										iUnit2 = gc.getInfoTypeForString("UNIT_AXEMAN")
								iUnit3 = gc.getInfoTypeForString("UNIT_AXEWARRIOR")
								iUnit4 = gc.getInfoTypeForString("UNIT_WARRIOR")
								pOwnerTeam = gc.getTeam(pOwner.getTeam())
								if pOwnerTeam.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG4")) and city.canTrain(iUnit1, 0, 0):
										iUnitType = iUnit1
								elif pOwnerTeam.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG2")) and city.canTrain(iUnit2, 0, 0):
										iUnitType = iUnit2
								elif pOwnerTeam.isHasTech(gc.getInfoTypeForString("TECH_BEWAFFNUNG")):
										iUnitType = iUnit3
								else:
										iUnitType = iUnit4

								iAnzahl = CvUtil.myRandom(city.getPopulation() - 1, "Number of Partisans") + 1
								for _ in range(iAnzahl):
										iPlot = CvUtil.myRandom(len(rebelPlotArray), "PartisanPlot")
										pUnit = pOwner.initUnit(iUnitType, rebelPlotArray[iPlot].getX(), rebelPlotArray[iPlot].getY(), UnitAITypes.UNITAI_ATTACK, DirectionTypes.DIRECTION_SOUTH)
										iDamage = CvUtil.myRandom(50, "Partisan damage")
										pUnit.setDamage(iDamage, iOwner)

				CvUtil.pyPrint("City Razed Event: %s" % (city.getName(),))

				# ***TEST***
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Stadt razed (Zeile 3116)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)

		def onCityAcquired(self, argsList):
				'City Acquired'
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				iPreviousOwner, iNewOwner, pCity, bConquest, bTrade = argsList
				iOriginalOwner = pCity.getOriginalOwner()
				CvUtil.pyPrint('City Acquired Event: %s' % (pCity.getName()))
				pPlayer = gc.getPlayer(iNewOwner)
				pPreviousOwner = gc.getPlayer(iPreviousOwner)
				# pPlot = pCity.plot()

				# PAE Debug Mark 9 begin
				if not bPAEDebugMark9:

					if bPAETimeCheck:
						start = time.clock()

					# Trait-Gebaeude anpassen
					PAE_City.doCheckTraitBuildings(pCity)
					PAE_City.doCheckGlobalTraitBuildings(iNewOwner, pCity, iPreviousOwner)

					# Check City of Dying General Bonus/Malus
					PAE_City.doCheckDyingGeneral(pCity, True)

					# Assimilation Tech (PAE V Patch 4)
					bAssimilation = False
					if not pPlayer.isBarbarian():
							bAssimilation = gc.getTeam(pPlayer.getTeam()).isHasTech(gc.getInfoTypeForString("TECH_ASSIMILATION"))

					# Szenarien
					sScenarioName = L.sScenarioName
					if sScenarioName == "FirstPunicWar":
							FirstPunicWar.onCityAcquired(pCity, iNewOwner)
					elif sScenarioName == "SecondPunicWar":
							SecondPunicWar.onCityAcquired(pCity, iNewOwner)
					elif sScenarioName == "WarOfDiadochiJD":
							Diadochi_JD.onCityAcquired(iPreviousOwner, iNewOwner, pCity, bConquest, bTrade)
					elif sScenarioName == "WegDerGoten":
							WegDerGoten.onCityAcquired(iPreviousOwner, iNewOwner, pCity)

					# War Weariness
					PAE_City.doWarWeariness(iPreviousOwner, iNewOwner)

					# PAE 7.24 Hauptstadt erobert, Karten des Verlierers werden schwarz
					PAE_Turn_Features.doLoseMaps(iPreviousOwner, pCity, bConquest)

					# 7.19.2 Popup bei Kulturflip, die Meldung allein wird leicht uebersehen
					if not bConquest and not bTrade and pPreviousOwner.isHuman():
							popupInfo = CyPopupInfo()
							popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
							popupInfo.setText(CyTranslator().getText("TXT_KEY_MISC_CITY_REVOLTED_JOINED", (pCity.getName(), pPlayer.getCivilizationDescriptionKey())))
							popupInfo.addPopup(iPreviousOwner)

					# PAE triumph movies when city is reconquered
					if pPlayer.isHuman():
							if iOriginalOwner == iNewOwner:
									if pPlayer.getCurrentEra() > 2:
											iVids = 3
									elif pPlayer.getCurrentEra() > 1:
											iVids = 2
									else:
											iVids = 1
									# GG dying movies starts at no 3 (CvWonderMovieScreen)
									iMovie = 1 + CvUtil.myRandom(iVids, "GG dying movie selection")

									popupInfo = CyPopupInfo()
									popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
									popupInfo.setData1(iMovie)  # dynamicID in CvWonderMovieScreen
									popupInfo.setData2(-1)  # fix pCity.getID()
									popupInfo.setData3(5)  # fix PAE Movie ID for reconquering cities
									popupInfo.setText(u"showWonderMovie")
									popupInfo.addPopup(iNewOwner)

									# PAE VII: Kultur wieder korrigieren
									iNewOwnerCulture = pCity.getCulture(iNewOwner)
									iPreviousOwnerCulture = pCity.getCulture(iPreviousOwner)
									if iNewOwnerCulture < iPreviousOwnerCulture:
											pCity.setCulture(iNewOwner, iPreviousOwnerCulture, 1)
											pCity.setCulture(iPreviousOwner, iNewOwnerCulture, 1)

									# PAE 7.11: Revolt reset
									pCity.setOccupationTimer(0)
									# PAE 7.24 nicht nach Barbaren, sonst lohnt Stadt im Buergerkrieg verlieren
									if iPreviousOwner != gc.getBARBARIAN_PLAYER():
										pCity.changePopulation(1) # kleiner Bonus (hidden citizens)

					# ------- Stadtnamenswechsel: Rename barbarian tribes (cities) B(xy) to C(xy)
					if iOriginalOwner == gc.getBARBARIAN_PLAYER() or iPreviousOwner == gc.getBARBARIAN_PLAYER():
							# get all city names (if AI has already founded that city)
							lCityNames = []
							iRange = gc.getMAX_PLAYERS()
							for i in range(iRange):
									for loopCity in CvUtil.getCities(gc.getPlayer(i)):
											lCityNames.append(loopCity.getName())

							NewCityName = ""
							# range a,b: a <= x < b (!)
							# PAE 7.23: bis B165
							for i in range(1, 166):
									if i < 10:
											zus = "0" + str(i)
									else:
											zus = str(i)

									BarbCityName = CyTranslator().getText("TXT_KEY_CITY_NAME_B" + zus, ())
									if pCity.getName() == BarbCityName:
											NewCityName = CyTranslator().getText("TXT_KEY_CITY_NAME_C" + zus, ())
											if NewCityName != "" and NewCityName != "NONE":
													if NewCityName not in lCityNames:
															pCity.setName(NewCityName, 0)
											break

							# Rename City to CityNameList when there is no B->C entry
							# Nicht bei Szenarien verwenden (sScenarioName wird ganz oben initialisiert)
							if NewCityName == "" and sScenarioName == "":
									pCity.setName(pPlayer.getNewCityName(), 0)

					PAE_City.correctCityBuildings(pCity, pPlayer, pPreviousOwner)

					# ------- Create partisans and slaves, catch great people (only during active war), nearest city riots
					if gc.getTeam(pPreviousOwner.getTeam()).isAtWar(pPlayer.getTeam()):
							# --- Partisans!
							if not bAssimilation and (not bTrade or bConquest) and not pPlayer.isBarbarian() and pPreviousOwner.isAlive():
									if iPreviousOwner != gc.getBARBARIAN_PLAYER():
											PAE_City.doPartisans(pCity, iPreviousOwner)

							# PAE 7.24 keine Sklaven und Deportation aus der eigenen Gruendung
							if not bAssimilation and iOriginalOwner != iNewOwner:
									# --- Slaves (max num = City Population)
									PAE_City.doCaptureSlaves(pCity, iNewOwner, iPreviousOwner)
									# ---- Settled slaves -> Freed Slaves (Befreite Sklaven)
									PAE_Sklaven.freeSlaves(pCity, pPlayer)
									# Deportation von Einwohnern => neuer Besitzer bekommt Auswanderer und Versorgungskarren
									if not bTrade:
											PAE_City.doDeportation(pCity, iNewOwner, iPreviousOwner)

							# --- Great People can be catched as unit to resettle
							PAE_City.catchGreatPeople(pCity, iNewOwner, iPreviousOwner, bAssimilation)

							# --- Wird eine Reliquie gefunden?
							PAE_City.getHolyRelic(pCity, iNewOwner)

							if iOriginalOwner != iNewOwner:
									if bConquest and iPreviousOwner != gc.getBARBARIAN_PLAYER() and pPreviousOwner.isAlive():
											# --- Nearest city revolts 33% chance
											if CvUtil.myRandom(3, "Nearest City revolt") == 1:
													PAE_City.doNextCityRevolt(pCity.getX(), pCity.getY(), iPreviousOwner, iNewOwner)

											# Siegesstele oder -tempel in die Stadt stellen (PAE V Patch 4)
											if iNewOwner != gc.getBARBARIAN_PLAYER():
													pTeam = gc.getTeam(pPlayer.getTeam())
													if not pTeam.isHasTech(gc.getInfoTypeForString("TECH_KRIEGERETHOS")):
															if pTeam.isHasTech(gc.getInfoTypeForString("TECH_BUCHSTABEN")):

																	iBuilding = gc.getInfoTypeForString("BUILDING_SIEGESSTELE")
																	if pTeam.isHasTech(gc.getInfoTypeForString("TECH_BELAGERUNG")):
																			iBuilding = gc.getInfoTypeForString("BUILDING_SIEGESTEMPEL")

																	if not pCity.isHasBuilding(iBuilding):
																			pCity.setNumRealBuilding(iBuilding, 1)

									# --- Getting Technology when conquering (Forschungsbonus)
									# --- PAE V Patch4: nur ab Pop 3 (sonst exploit)
									if bConquest and (bAssimilation or pCity.getPopulation() > 2):
											PAE_City.getTechOnConquer(pCity, iPreviousOwner, iNewOwner)

									# Ab Tech Assimilation
									if bAssimilation:
											for _ in range(2):
													pNewUnit = CvUtil.spawnUnit(gc.getInfoTypeForString("UNIT_GOLDKARREN"), pCity.plot(), pPlayer)
													pNewUnit.finishMoves()

											# Stadtpop soll min. 5 sein (PAE V Patch 4)
											# TODO: was wenn die vorher schon kleiner war?
											if pCity.getPopulation() < 5:
													pCity.setPopulation(5)

									else:
											# --- Getting goldkarren / treasure / Beutegold ------
											# --- Kein Goldkarren bei Assimilierung
											if iNewOwner != gc.getBARBARIAN_PLAYER():
													PAE_City.getGoldkarren(pCity, pPlayer)
											if pCity.getPopulation() > 2:
													PAE_City.doRefugeeToNeighborCity(pCity, iPreviousOwner, iNewOwner)

											# set city slaves to null
											if not bTrade:
													PAE_Sklaven.doEnslaveCity(pCity)


									# --- Vasallen-Feature / Vassal feature
									# iPreviousOwner,iNewOwner,pCity,bConquest,bTrade = argsList
									if not gc.getGame().isOption(GameOptionTypes.GAMEOPTION_NO_VASSAL_STATES) and pPreviousOwner.isAlive():
											PAE_Vassal.onCityAcquired(pCity, iNewOwner, iPreviousOwner)

									# due to Civil War feature
									if bTrade and iNewOwner == gc.getBARBARIAN_PLAYER():
											for _ in range(2):
													iRebel = PAE_Barbaren.getPartisan(pPreviousOwner)
													gc.getPlayer(gc.getBARBARIAN_PLAYER()).initUnit(iRebel, pCity.getX(), pCity.getY(), UnitAITypes.UNITAI_CITY_DEFENSE, DirectionTypes.DIRECTION_SOUTH)
							# --- if iOriginalOwner != iNewOwner

							# PAE Provinzcheck
							PAE_City.doCheckCityState(pCity)

					# PAE VII: Islam automatisch verbreiten
					iReligion = gc.getInfoTypeForString("RELIGION_ISLAM")
					if pPlayer.getStateReligion() == iReligion:
							pCity.setHasReligion(iReligion, 1, 1, 0)

					if bPAETimeCheck:
						print("Dauer (onCityAcquired), iPreviousOwner: %d, iNewOwner: %d" % (iPreviousOwner,iNewOwner), time.clock() - start)

				# PAE Debug Mark 9 end

		def onCityAcquiredAndKept(self, argsList):
				'City Acquired and Kept'
				iOwner, pCity = argsList

				# iOwner funktioniert nicht und ist immer 0 !!! Deshalb muss es aus pCity geholt werden
				# iOwner = pCity.getOwner()
				# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("onCityAcquiredAndKept: ",iOwner)), None, 2, None, ColorTypes(10), 0, 0, False, False)

				#### Message - Wonder capturing ####
				PAE_City.doMessageWonderCapture(pCity)

				# CvUtil.pyPrint('City Acquired and Kept Event: %s' %(pCity.getName()))

		def onCityLost(self, argsList):
				'City Lost'
				city = argsList[0]
				# PAE 7.24 Hauptstadt merken, Kartenverlust in onCityAcquired
				PAE_Turn_Features.checkLostCapital(city)
				player = PyPlayer(city.getOwner())
				PAE_City.doCheckGlobalTraitBuildings(city.getOwner())
				# 7.22 Sicht auf Stadt mit Sonderauftrag zuruecknehmen, ScriptData geht mit der Stadt verloren
				PAE_Trade.removeSpecialOrderVisibility(city)
				if not self.__LOG_CITYLOST:
						return
				CvUtil.pyPrint('City %s was lost by Player %d Civilization %s' % (city.getName(), player.getID(), player.getCivilizationName()))

		def onCultureExpansion(self, argsList):
				## Platy WorldBuilder ##
				if CyGame().GetWorldBuilderMode() and not CvPlatyBuilderScreen.bPython:
						return
				## Platy WorldBuilder ##
				# 'City Culture Expansion'
				pCity = argsList[0]
				# iPlayer = argsList[1]
				CvUtil.pyPrint("City %s's culture has expanded" % (pCity.getName(),))

		def onCityGrowth(self, argsList):
				'City Population Growth'
				pCity = argsList[0]
				iPlayer = argsList[1]
				# CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("onCityGrowth: ",iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				pPlayer = gc.getPlayer(iPlayer)

				# AI soll zu 90% nicht mehr wachsen, wenn die Stadt ungluecklich wird
				# und zu 80% wenn ungesund wird
				# PAE V: dabei soll sie einen Getreidekarren erstellen
				if not pPlayer.isHuman():
						iChance = 0
						if pCity.goodHealth() < pCity.badHealth(False) - 1:
								iChance = 8
						if pCity.happyLevel() < pCity.unhappyLevel(0) - 1:
								iChance = 9
						if iChance > 0:
								if CvUtil.myRandom(10, "AI Wachstum vermeiden") < iChance:
										if pCity.getPopulation() > 1:
												pCity.changePopulation(-1)
										# Getreidekarren erstellen (20%)
										if CvUtil.myRandom(5, "Getreidekarren erstellen (20%)") == 1:
												# Hegemon herausfinden. Wenn es einen gibt, bekommt der den Karren
												pHegemon = pPlayer
												iTeam = pPlayer.getTeam()
												pTeam = gc.getTeam(iTeam)
												iRange = gc.getMAX_PLAYERS()
												for i in range(iRange):
														pLoopPlayer = gc.getPlayer(i)
														if pLoopPlayer.isAlive():
																iTeam = pLoopPlayer.getTeam()
																if pTeam.isVassal(iTeam):
																		pHegemon = pLoopPlayer
																		break

												iNewUnit = gc.getInfoTypeForString("UNIT_SUPPLY_FOOD")
												CvUtil.spawnUnit(iNewUnit, pCity.plot(), pHegemon)

												if pHegemon.isHuman():
														CyInterface().addMessage(pHegemon.getID(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_GET_UNIT_SUPPLY_FOOD", (pCity.getName(),)),
														"AS2D_BUILD_GRANARY", 2, gc.getUnitInfo(iNewUnit).getButton(), ColorTypes(8), pCity.getX(), pCity.getY(), True, True)


				# CvUtil.pyPrint("%s has grown to size %i" %(pCity.getName(),pCity.getPopulation()))
				if pPlayer.isHuman():
					if pPlayer.isOption(PlayerOptionTypes.PLAYEROPTION_PAE_MESSAGE_CITY_GROWTH):
						iPop = pCity.getPopulation()
						CyInterface().addMessage(pCity.getOwner(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GROWTH",
						(pCity.getName(), iPop)), None, 2, None, ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

						# Warnung: Risk of City Fire
						if iPop > 5 and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_ZISTERNE")):
							CyInterface().addMessage(pCity.getOwner(), True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GROWTH_FIRE2",
							(pCity.getName(),)), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(13), pCity.getX(), pCity.getY(), True, True)
						elif iPop > 2 and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_BRUNNEN")):
							CyInterface().addMessage(pCity.getOwner(), True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GROWTH_FIRE1",
							(pCity.getName(),)), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(13), pCity.getX(), pCity.getY(), True, True)

					# Warnung: No units in city
					if pCity.plot().getNumDefenders(iPlayer) == 0:
						CyInterface().addMessage(pCity.getOwner(), True, 20, CyTranslator().getText("TXT_KEY_MESSAGE_CITY_GROWTH_NO_UNITS",
						(pCity.getName(),)), None, 2, "Art/Interface/Buttons/General/button_alert_new.dds", ColorTypes(13), pCity.getX(), pCity.getY(), True, True)


				# Kolonie / Provinz ----------
				PAE_City.doCheckCityState(pCity)
				# ----------------------------

				# Negatives Nahrungslager durch Stadtstatusgebaeude vermeiden (Flunky)
				if pCity.getFood() < 0:
						pCity.setFood(0)

				# Szenarien
				sScenarioName = L.sScenarioName
				if sScenarioName == "WegDerGoten":
						WegDerGoten.onCityGrowth(pCity,iPlayer)


		def onCityDoTurn(self, argsList):
				'City Production'
				pCity = argsList[0]
				iPlayer = argsList[1]
				#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("onCityDoTurn: ",iPlayer)), None, 2, None, ColorTypes(10), 0, 0, False, False)
				pPlayer = gc.getPlayer(iPlayer)
				iTeam = pPlayer.getTeam()
				pTeam = gc.getTeam(iTeam)
				# pCityPlot = pCity.plot()
				popCity = pCity.getPopulation()
				# iGameTurn = gc.getGame().getGameTurn()
				iGameTurnYear = gc.getGame().getGameTurnYear()
				iGameTurnFounded = pCity.getGameTurnFounded()

				CvAdvisorUtils.cityAdvise(pCity, iPlayer)

				# PAE Debug Mark 10 begin
				if not bPAEDebugMark10:

					if bPAETimeCheck:
						start = time.clock()

					#if iPlayer == gc.getBARBARIAN_PLAYER():
					#		PAE_City.doUnitSupply(pCity, iPlayer)
					#		return

					# PAE 7.11d: Reset Statthaltertribut
					iBuilding = gc.getInfoTypeForString("BUILDING_PROVINZPALAST")
					if pCity.isHasBuilding(iBuilding):
							if CvUtil.getScriptData(pCity, ["tribut"], 0):
									CvUtil.removeScriptData(pCity, "tribut")

					# prevent negative culture due to civil war
					iBuilding = gc.getInfoTypeForString("BUILDING_CIVIL_WAR")
					if pCity.isHasBuilding(iBuilding):
							if pCity.getCulture(pCity.getOwner()) <= 0:
									pCity.setCulture(pCity.getOwner(), 1, True)

					# Trade feature: Check for free bonuses aquired via trade (Boggy)
					PAE_Trade.doCityCheckFreeBonuses(pCity)

					# Check City: Auswirkungen Dying General
					if pPlayer.isHuman():
							PAE_City.doCheckDyingGeneral(pCity, False)
					# +++++ AI Cities defend with bombardment of located units (Stadtverteidigung/Stadtbelagerung)
					# +++++ AI Hires Units (mercenaries)
					else:
							PAE_City.AI_defendAndHire(pCity, iPlayer)
							# PAE 7.24 Statthalter stellt bei Belagerung einen Versorger bereit
							PAE_City.AI_doGovernorWagon(pCity, iPlayer)

					# MESSAGE: city growing
					if pPlayer.isHuman() and not gc.getGame().isHotSeat():
							PAE_City.doMessageCityGrowing(pCity)

					# PAE V: Stadtversorgung / City supply: Troubles/Starvation because of unit maintenance in city (food)
					PAE_City.doUnitSupply(pCity, iPlayer)

					PAE_City.removeNoBonusNoBuilding(pCity)

					PAE_City.removeCivicBuilding(pCity)

					# Emigrants leave city when unhappy / Auswanderer verlassen die Stadt, wenn unzufrieden
					if popCity > 3:
							if pTeam.isHasTech(gc.getInfoTypeForString("TECH_COLONIZATION")):
									PAE_City.doEmigrantSpawn(pCity)

					# Stadtbrand
					iBuilding = gc.getInfoTypeForString("BUILDING_FIRE")
					if pCity.isHasBuilding(iBuilding):
							PAE_City.doStadtbrand(pCity)
					# 7.23: Stadtruinen verschwinden nach einigen Runden
					PAE_City.doCityRuinsDecay(pCity)
					# Stadtseuche
					iBuilding = gc.getInfoTypeForString("BUILDING_SEUCHE")
					if pCity.isHasBuilding(iBuilding):
							PAE_City.doStadtseuche(pCity)

					# LEPROSY (Lepra) and PLAGUE (Pest), Lepra ab 5, Pest ab 9, CIV-Event Influenza (Grippe)
					iBuildingPlague = gc.getInfoTypeForString("BUILDING_PLAGUE")
					bDecline = pCity.isHasBuilding(iBuildingPlague)
					# Pest Auswirkungen
					# if city suffers from plague
					if bDecline:
							PAE_City.doPlagueEffects(pCity)
					# Pest ab 9
					elif pCity.getPopulation() >= 9:
							bDecline = PAE_City.doSpawnPest(pCity)

					# Lepra ab 5
					if not bDecline and pCity.getPopulation() >= 5:
							bDecline = PAE_City.doLeprosy(pCity)
							
					# PAE 7.18 game option Pandora
					if not bDecline:
						if gc.getGame().isOption(GameOptionTypes.GAMEOPTION_PAE_PANDORA):
							if pCity.badHealth(False) > pCity.goodHealth():
								if CvUtil.myRandom(2, "GameOptionPandora") == 1:
									PAE_City.doSpawnPestToCity(pCity)
									return

					# Slaves (Check jede 3. Runde): freier Buerger
					if iPlayer != gc.getBARBARIAN_PLAYER() and iGameTurnFounded % 3 == 0:
							# PAE 6.2: Freier Buerger in der Funktion freeCitizen deaktiviert (Funktion wird aber benoetigt)
							iCitySlaves = PAE_Sklaven.freeCitizen(pCity)
							# Sklavenerhalt: Available slave (2%) - Schwaechung bei christlicher Religion
							# Wenn Sklave ansaessig ist oder bei nem Sklavenmarkt (ab PAE 7.17: Sklavenquartiere)
							if iCitySlaves > 0 or pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_SKLAVENQUARTIERE")):
									PAE_Sklaven.spawnSlave(pCity, iCitySlaves)

					# Gladiators
					iCityGlads = PAE_Sklaven.freeCitizenGlad(pCity)
					if iCityGlads > 0 and not pCity.isHasBuilding(gc.getInfoTypeForString("BUILDING_GLADIATORENSCHULE")):
							# Gladiator Unit (nur wenn bereits keine Gladiatorenschule in der Stadt steht)
							pTeam = gc.getTeam(pPlayer.getTeam())
							bTeamHasGladiators = pTeam.isHasTech(gc.getInfoTypeForString("TECH_GLADIATOR2"))
							if bTeamHasGladiators:
									iCityGlads = PAE_Sklaven.spawnGlad(pCity, iCityGlads)
									# ***TEST***
									#CyInterface().addMessage(gc.getGame().getActivePlayer(), True, 10, CyTranslator().getText("TXT_KEY_MESSAGE_TEST",("Sklave zu Gladiator (Zeile 3881)",1)), None, 2, None, ColorTypes(10), 0, 0, False, False)
							# Gladiator is dying . pro Glad 1%., min 3% (jede 3. Runde)
							if iCityGlads > 0 and iGameTurnFounded % 3 == 2:
									PAE_Sklaven.dyingGlad(pCity, iCityGlads, bTeamHasGladiators)

					# Settled Slaves (Check jede 3. Runde):
					if iGameTurnFounded % 3 == 1:
							PAE_Sklaven.dyingBuildingSlave(pCity)

					# PAE Provinzcheck
					bCheckCityState = False
					# City Rebellion
					# bRebellion = False
					# City Revolts / Stadt Revolten
					if pCity.getOccupationTimer() > 0:
							# kann Stadt nicht zerstören
							bRevoltEnd = PAE_City.doCityCheckRevoltEnd(pCity)
							if not bRevoltEnd and pCity.getPopulation() > 1:
									# kann Stadt nicht zerstören
									bCheckCityState = PAE_City.doRevoltShrink(pCity)
					# PAE 7.24 Stadtaufstand kommt aus der Loyalitaet, siehe PAE_City.doLoyaltyRevolt

					# Judenaufstand Judentum: 2%, ab 200 BC
					bRevolt = False
					if iGameTurnYear > -200:
							if pCity.isHolyCityByType(gc.getInfoTypeForString("RELIGION_JUDAISM")):
									# Stadt wird barbarisch (pCity Pointer weg!)
									bRevolt = PAE_City.doJewRevolt(pCity)
									if bRevolt: pCity = None


					# Weiterführende Aktionen...
					if not bRevolt and not pCity.isNone():

							# PAE 7.15
							PAE_City.doHealPirates(pCity)

							# PAE 7.15: remove Fiscus Hall (Capitatio) / Abgabenstelle / Kopfsteuer
							PAE_Christen.doCheckFiscusHall(pCity)

							# ab PAE 6.14: Allgemeine Religionskonflikte
							# Religionskonflikt PHASE 3
							if not PAE_Christen.removePagans(pCity):
									# PAE 7.x - Religionskonflikt PHASE 1
									PAE_Christen.doReligionsKonflikt(pCity)

							# CivilWar, Stadt kann barbarisch werden (pCity pointer weg!)
							bRevolt = PAE_City.doCheckCivilWar(pCity)

							# --- Provinz Tributzahlung Statthalter
							# --- Ca 3% pro Runde = PAE IV
							# kann Pointer zu Stadt zerstören!
							if not bRevolt:
									bRevolt = PAE_City.provinceTribute(pCity)

							# PAE Provinzcheck
							if not bRevolt and bCheckCityState:
									PAE_City.doCheckCityState(pCity)


					if bPAETimeCheck:
						if pCity is None or bRevolt:
							print("Dauer (onCityDoTurn), iPlayer: %d" % iPlayer, time.clock() - start)
						else:
							print("Dauer (onCityDoTurn), iPlayer: %d, City: %s" % (iPlayer, pCity.getName()), time.clock() - start)

				# PAE Debug Mark 10 end

		def onCityBuildingUnit(self, argsList):
				'City begins building a unit'
				pCity = argsList[0]
				iUnitType = argsList[1]
				if not self.__LOG_CITYBUILDING:
						return
				CvUtil.pyPrint("%s has begun building a %s" % (pCity.getName(), gc.getUnitInfo(iUnitType).getDescription()))

		def onCityBuildingBuilding(self, argsList):
				'City begins building a Building'
				pCity = argsList[0]
				iBuildingType = argsList[1]
				if not self.__LOG_CITYBUILDING:
						return
				CvUtil.pyPrint("%s has begun building a %s" % (pCity.getName(), gc.getBuildingInfo(iBuildingType).getDescription()))

		def onCityRename(self, argsList):
				'City is renamed'
				pCity = argsList[0]
				if pCity.getOwner() == gc.getGame().getActivePlayer():
						self.__eventEditCityNameBegin(pCity, True)

		def onCityHurry(self, argsList):
				'City is renamed'
				pCity = argsList[0]
				iHurryType = argsList[1]

				## PB Mod ##
				if CvUtil.isPBMod():
						# EE
						if (pCity.getOwner() == gc.getGame().getActivePlayer()
							and iHurryType == 0):
							if "__ee_whip_played" not in self.__dict__:
								# Check if previous instance is running
								bPlay = True
								if "__ee_whip_handle" in self.__dict__:
									if CyAudioGame().Is2DSoundPlaying(self.__ee_whip_handle):
										bPlay = False
									else:
										CyAudioGame().Destroy2DSound(self.__ee_whip_handle)
										del self.__dict__["__ee_whip_handle"]

								if bPlay:
									r = gc.getASyncRand().get(500, "Whip ASYNC")
									# CvUtil.pyPrint("EE_WHIP random val: %i" % (r,))
									if r == 0:
										self.__ee_whip_played = True
										self.__ee_whip_handle = CyAudioGame().Play2DSound("AS2D_MOD_EE_WHIP")

									elif r <= 5:
										# can trigger more than once
										# self.__ee_whip_played = True
										self.__ee_whip_handle = CyAudioGame().Play2DSound("AS2D_MOD_EE_WHIP_SHORT")
				## PB Mod ##

				# Kolonie / Provinz ----------
				PAE_City.doCheckCityState(pCity)
				# ----------------------------

		def onVictory(self, argsList):
				'Victory'
				iTeam, iVictory = argsList
				if iVictory >= 0 and iVictory < gc.getNumVictoryInfos():
						victoryInfo = gc.getVictoryInfo(int(iVictory))
						CvUtil.pyPrint("Victory!  Team %d achieves a %s victory" % (iTeam, victoryInfo.getDescription()))

		def onVassalState(self, argsList):
				'Vassal State'
				iMaster, iVassal, bVassal = argsList

				if bVassal:
						CvUtil.pyPrint("Team %d becomes a Vassal State of Team %d" % (iVassal, iMaster))
				else:
						CvUtil.pyPrint("Team %d revolts and is no longer a Vassal State of Team %d" % (iVassal, iMaster))

				# Szenarien
				sScenarioName = L.sScenarioName
				if sScenarioName == "WegDerGoten":
						WegDerGoten.onVassalState(argsList)

		def onGameUpdate(self, argsList):
				'sample generic event, called on each game turn slice'
				# genericArgs = argsList[0][0]  # tuple of tuple of my args
				# turnSlice = genericArgs[0]

				# PAE 7.24: Handelsrouten nach dem Diplofenster wieder oeffnen
				CvScreensInterface.traderouteAdvisor2.checkReopen()

				## PB Mod ##
				global iPlayerOptionCheck
				if CvUtil.isPBMod():
						if iPlayerOptionCheck > 0:
							iPlayerOptionCheck -= 1
							if iPlayerOptionCheck == 0:
								check_stack_attack()
								check_show_ressources()
				## PB Mod ##
				# Civ4 shell funktioniert nicht auf dem PB Server, ist sowieso primär als Debugtool nötig
				if not CvUtil.isPBMod():
					if CIV4_SHELL:
							civ4Console.update(self.glob, self.loc)
					# Added by Gerikes for OOS logging.
					OOSLogger.doGameUpdate()
					# End added by Gerikes for OOS logging.

		def onMouseEvent(self, argsList):
				'mouse handler - returns 1 if the event was consumed'
				eventType, mx, my, px, py, interfaceConsumed, screens = argsList
				if px != -1 and py != -1:
						if eventType == self.EventLButtonDown:
								if self.bAllowCheats and self.bCtrl and self.bAlt and CyMap().plot(px, py).isCity() and not interfaceConsumed:
										# Launch Edit City Event
										self.beginEvent(CvUtil.EventEditCity, (px, py))
										return 1

								elif self.bAllowCheats and self.bCtrl and self.bShift and not interfaceConsumed:
										# Launch Place Object Event
										self.beginEvent(CvUtil.EventPlaceObject, (px, py))
										return 1

				if eventType == self.EventBack:
						return CvScreensInterface.handleBack(screens)
				elif eventType == self.EventForward:
						return CvScreensInterface.handleForward(screens)

				return 0

		#################### TRIGGERED EVENTS ##################

		# BTS Original

		def __eventPlaceObjectBegin(self, argsList):
				'Place Object Event'
				CvDebugTools.CvDebugTools().initUnitPicker(argsList)

		def __eventPlaceObjectApply(self, playerID, userData, popupReturn):
				'Place Object Event Apply'
				if getChtLvl() > 0:
						CvDebugTools.CvDebugTools().applyUnitPicker((popupReturn, userData))

		def __eventAwardTechsAndGoldBegin(self, argsList):
				'Award Techs & Gold Event'
				CvDebugTools.CvDebugTools().cheatTechs()

		def __eventAwardTechsAndGoldApply(self, playerID, netUserData, popupReturn):
				'Award Techs & Gold Event Apply'
				if getChtLvl() > 0:
						CvDebugTools.CvDebugTools().applyTechCheat((popupReturn))

		def __eventShowWonderBegin(self, argsList):
				'Show Wonder Event'
				CvDebugTools.CvDebugTools().wonderMovie()

		def __eventShowWonderApply(self, playerID, netUserData, popupReturn):
				'Wonder Movie Apply'
				if getChtLvl() > 0:
						CvDebugTools.CvDebugTools().applyWonderMovie((popupReturn))

		# BTS Original kann bei Bedarf aus dem Originalcode kopiert werden ------

		## Platy WorldBuilder ##
		def __eventEditUnitNameBegin(self, argsList):
				pUnit = argsList
				popup = PyPopup.PyPopup(CvUtil.EventEditUnitName, EventContextTypes.EVENTCONTEXT_ALL)
				popup.setUserData((pUnit.getID(), pUnit.getOwner()))
				popup.setBodyString(localText.getText("TXT_KEY_RENAME_UNIT", ()))
				popup.createEditBox(pUnit.getNameNoDesc())
				popup.setEditBoxMaxCharCount(25)
				popup.launch()

		def __eventEditUnitNameApply(self, playerID, userData, popupReturn):
				unit = gc.getPlayer(userData[1]).getUnit(userData[0])
				newName = popupReturn.getEditBoxString(0)
				unit.setName(newName)
				if CyGame().GetWorldBuilderMode():
						WBUnitScreen.WBUnitScreen(CvPlatyBuilderScreen.CvWorldBuilderScreen()).placeStats()
						WBUnitScreen.WBUnitScreen(CvPlatyBuilderScreen.CvWorldBuilderScreen()).placeCurrentUnit()

		def __eventEditCityNameBegin(self, city, bRename):
				popup = PyPopup.PyPopup(CvUtil.EventEditCityName, EventContextTypes.EVENTCONTEXT_ALL)
				popup.setUserData((city.getID(), bRename, city.getOwner()))
				popup.setHeaderString(localText.getText("TXT_KEY_NAME_CITY", ()))
				popup.setBodyString(localText.getText("TXT_KEY_SETTLE_NEW_CITY_NAME", ()))
				popup.createEditBox(city.getName())
				popup.setEditBoxMaxCharCount(15)
				popup.launch()

		def __eventEditCityNameApply(self, playerID, userData, popupReturn):
				city = gc.getPlayer(userData[2]).getCity(userData[0])
				cityName = popupReturn.getEditBoxString(0)
				city.setName(cityName, not userData[1])
				if CyGame().GetWorldBuilderMode() and not CyGame().isInAdvancedStart():
						WBCityEditScreen.WBCityEditScreen().placeStats()

		def __eventWBPlayerScriptPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				dData = CvUtil.decode_script_data(sScript)
				for key in dData:
						CvUtil.addScriptData(gc.getPlayer(userData[0]), key, dData[key])
				WBPlayerScreen.WBPlayerScreen().placeScript()
				return

		def __eventWBCityScriptPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				pCity = gc.getPlayer(userData[0]).getCity(userData[1])
				dData = CvUtil.decode_script_data(sScript)
				for key in dData:
						CvUtil.addScriptData(pCity, key, dData[key])
				WBCityEditScreen.WBCityEditScreen().placeScript()
				return

		def __eventWBUnitScriptPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				pUnit = gc.getPlayer(userData[0]).getUnit(userData[1])
				dData = CvUtil.decode_script_data(sScript)
				for key in dData:
						CvUtil.addScriptData(pUnit, key, dData[key])
				WBUnitScreen.WBUnitScreen(CvPlatyBuilderScreen.CvWorldBuilderScreen()).placeScript()
				return

		def __eventWBScriptPopupBegin(self):
				return

		def __eventWBGameScriptPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				dData = CvUtil.decode_script_data(sScript)
				for key in dData:
						CvUtil.addScriptData(CyGame(), key, dData[key])
				WBGameDataScreen.WBGameDataScreen(CvPlatyBuilderScreen.CvWorldBuilderScreen()).placeScript()
				return

		def __eventWBPlotScriptPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				pPlot = CyMap().plot(userData[0], userData[1])
				dData = CvUtil.decode_script_data(sScript)
				for key in dData:
						CvUtil.addScriptData(pPlot, key, dData[key])
				WBPlotScreen.WBPlotScreen().placeScript()
				return

		def __eventWBLandmarkPopupApply(self, playerID, userData, popupReturn):
				sScript = popupReturn.getEditBoxString(0)
				pPlot = CyMap().plot(userData[0], userData[1])
				iPlayer = userData[2]
				if userData[3] > -1:
						pSign = CyEngine().getSignByIndex(userData[3])
						iPlayer = pSign.getPlayerType()
						CyEngine().removeSign(pPlot, iPlayer)
				if sScript:
						if iPlayer == gc.getBARBARIAN_PLAYER():
								CyEngine().addLandmark(pPlot, CvUtil.convertToStr(sScript))
						else:
								CyEngine().addSign(pPlot, iPlayer, CvUtil.convertToStr(sScript))
				WBPlotScreen.iCounter = 10
				return
		## Platy WorldBuilder ##

		## Break Endless AI Turn by Xyth ##
		def BreakEndlessAITurn(self, iPlayer):
			pPlayer = gc.getPlayer(iPlayer)
			CyInterface().addImmediateMessage("DEBUG: Attempting to break endless AI turn!", "")
			#print "### BREAK ENDLESS AI TURN ###"
			text = u"Active Player: %d (%s)" % (pPlayer.getID(), gc.getCivilizationInfo(pPlayer.getCivilizationType()).getDescription())
			CyInterface().addImmediateMessage(text, "")
			(loopUnit, iter) = pPlayer.firstUnit(False)
			while(loopUnit):
				if loopUnit.movesLeft() > 0 or loopUnit.getGroup().readyToMove(False):
					#print "- Unit %d: %s at (%d, %d) Moves = %d, Cargo = %d, Group = %d" % (loopUnit.getID(), loopUnit.getName(), loopUnit.getX(), loopUnit.getY(), loopUnit.movesLeft(), loopUnit.getCargo(), loopUnit.getGroupID())
					loopUnit.finishMoves()
				(loopUnit, iter) = pPlayer.nextUnit(iter, False)
		## Break Endless AI Turn by Xyth ##


## PB Mod - Functions ##

def check_stack_attack():
	iPlayer = gc.getGame().getActivePlayer()
	if (iPlayer != -1
			# and not CyGame().isPitbossHost() and CyGame().isPitboss()
			and gc.getPlayer(iPlayer).isOption(PlayerOptionTypes.PLAYEROPTION_STACK_ATTACK)):
		szBody = localText.getText("TXT_KEY_MOD_POPUP_WARNING_STACK_ATTACK", ())
		popupInfo = CyPopupInfo()
		popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_TEXT)
		popupInfo.setText(szBody)
		popupInfo.addPopup(iPlayer)

def check_show_ressources():
	iPlayer = gc.getGame().getActivePlayer()
	# Requires implementation of doControlWithoutWidget in DLL. Comment in after implementation.
	if CvUtil.isPBMod():
		if (iPlayer != -1 and gc.getPlayer(iPlayer).isOption(PlayerOptionTypes.PLAYEROPTION_MODDER_1)):
			CvUtil.pyPrint('toggle resource symbols on')
			bResourceOn = ControlTypes.CONTROL_RESOURCE_ALL + 1001
			CyGame().doControlWithoutWidget(bResourceOn)  # Ctrl+r

def genEndTurnSave(iGameTurn, iPlayerTurnActive):
	# To creates a save shortly before the turn ends
	if not CyGame().isPitbossHost():
		return

	altroot = gc.getAltrootDir()
	filename = "%s\\Saves\\multi\\auto\\EndSave_T%i.CivBeyondSwordSave" % (altroot, iGameTurn,)
	PB = CyPitboss()
	PB.consoleOut("Save '" + filename + "' ...")

	# Backup current state
	td = PB.getTurnTimeLeft()  # Simply 0!? No, timer of next round will be returned instead of 0
	iP = CyGame().getPausePlayer()  # -1
	#PB.consoleOut("Timer is %d " % (td,))

	# Minimal bound of timer in save
	tdMax = CyGame().getPitbossTurnTime() * 3600 * 4 - 1
	# PB.consoleOut("Compare timers: " + str(td) + ", " + str(tdMax))
	if td < 60 * 4 or td == tdMax:
		timer_change = 60 * 4 - td  # One minute
	else:
		timer_change = 0

	# Avoid turn change on reload
	gc.getPlayer(iPlayerTurnActive).setTurnActive(True)
	CyGame().setPausePlayer(iPlayerTurnActive)
	if PB.getTurnTimer():
		CyGame().incrementTurnTimer(timer_change)

	# Save paused game
	PB.save(filename)

	# Restore current state
	if PB.getTurnTimer():
		CyGame().incrementTurnTimer(-timer_change)

	CyGame().setPausePlayer(iP)
	gc.getPlayer(iPlayerTurnActive).setTurnActive(False)

	PB.consoleOut("Done")
## PB Mod - Functions End ##
