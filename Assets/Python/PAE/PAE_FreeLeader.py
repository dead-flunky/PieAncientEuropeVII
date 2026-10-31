# 7.19.2 Freie Leaderwahl in Szenarien
# WBS: FreeLeader=1 im BeginPlayer Block
# Spieler ScriptData Key FL

# Imports
from CvPythonExtensions import (CyGlobalContext, CyTranslator, CyPopupInfo, ButtonPopupTypes)
import CvUtil

import PAE_City

# Defines
gc = CyGlobalContext()


def isFreeLeader(pPlayer):
		return CvUtil.getScriptData(pPlayer, ["FL"], 0) == 1


# Leader der eigenen Civ, ohne Leader anderer Spieler
def getLeaderChoices(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		iCiv = pPlayer.getCivilizationType()
		if iCiv == -1:
				return []
		pCivInfo = gc.getCivilizationInfo(iCiv)
		lUsed = []
		for i in range(gc.getMAX_CIV_PLAYERS()):
				if i != iPlayer and gc.getPlayer(i).isEverAlive():
						lUsed.append(gc.getPlayer(i).getLeaderType())
		lLeaders = []
		for iLeader in range(gc.getNumLeaderHeadInfos()):
				if pCivInfo.isLeaders(iLeader):
						if iLeader == pPlayer.getLeaderType() or iLeader not in lUsed:
								lLeaders.append(iLeader)
		return lLeaders


def _getLeaderText(iLeader):
		pLeaderInfo = gc.getLeaderHeadInfo(iLeader)
		lTraits = []
		for iTrait in range(gc.getNumTraitInfos()):
				if pLeaderInfo.hasTrait(iTrait):
						lTraits.append(gc.getTraitInfo(iTrait).getDescription())
		if lTraits:
				return u"%s (%s)" % (pLeaderInfo.getDescription(), u", ".join(lTraits))
		return pLeaderInfo.getDescription()


# Gibt False zurueck wenn es nichts zu waehlen gibt
def doPopup(iPlayer):
		pPlayer = gc.getPlayer(iPlayer)
		if not isFreeLeader(pPlayer):
				return False
		lLeaders = getLeaderChoices(iPlayer)
		if len(lLeaders) < 2:
				return False
		popupInfo = CyPopupInfo()
		popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON)
		popupInfo.setText(CyTranslator().getText("TXT_KEY_POPUP_FREE_LEADER", (pPlayer.getCivilizationShortDescription(0),)))
		popupInfo.setOnClickedPythonCallback("popupFreeLeader")
		popupInfo.setData1(iPlayer)
		for iLeader in lLeaders:
				popupInfo.addPythonButton(_getLeaderText(iLeader), gc.getLeaderHeadInfo(iLeader).getButton())
		popupInfo.addPopup(iPlayer)
		return True


def doDawnOfMan(iPlayer):
		popupInfo = CyPopupInfo()
		popupInfo.setButtonPopupType(ButtonPopupTypes.BUTTONPOPUP_PYTHON_SCREEN)
		popupInfo.setText(u"showDawnOfMan")
		popupInfo.addPopup(iPlayer)


def _getTraitPromos(iLeader):
		pLeaderInfo = gc.getLeaderHeadInfo(iLeader)
		lPromos = []
		for iTrait in range(gc.getNumTraitInfos()):
				if pLeaderInfo.hasTrait(iTrait):
						for iPromo in range(gc.getNumPromotionInfos()):
								if gc.getTraitInfo(iTrait).isFreePromotion(iPromo) and iPromo not in lPromos:
										lPromos.append(iPromo)
		return lPromos


# Netzmeldung 777, auf allen Rechnern
def doChangeLeader(iPlayer, iLeader):
		pPlayer = gc.getPlayer(iPlayer)
		iOldLeader = pPlayer.getLeaderType()
		if isFreeLeader(pPlayer) and iLeader != iOldLeader and iLeader in getLeaderChoices(iPlayer):
				# Standardname mitwechseln, eigener Name aus dem Szenario bleibt
				pOldInfo = gc.getLeaderHeadInfo(iOldLeader)
				szName = pPlayer.getNameKey()
				bDefaultName = szName == pOldInfo.getTextKey() or szName == pOldInfo.getDescription()

				lOldPromos = _getTraitPromos(iOldLeader)
				pPlayer.changeLeader(iLeader)
				if bDefaultName:
						pPlayer.setName(u"")
				lNewPromos = _getTraitPromos(iLeader)

				# Trait Befoerderungen vorhandener Einheiten anpassen
				(pUnit, pIter) = pPlayer.firstUnit(False)
				while pUnit:
						iCombat = pUnit.getUnitCombatType()
						for iPromo in lOldPromos:
								if iPromo not in lNewPromos and pUnit.isHasPromotion(iPromo):
										pUnit.setHasPromotion(iPromo, False)
						if iCombat != -1:
								for iPromo in lNewPromos:
										if iPromo not in lOldPromos and gc.getPromotionInfo(iPromo).getUnitCombat(iCombat):
												pUnit.setHasPromotion(iPromo, True)
						(pUnit, pIter) = pPlayer.nextUnit(pIter, False)

				# Trait Gebaeude anpassen
				lGlobal = [
						(gc.getInfoTypeForString("TRAIT_MARITIME"), gc.getInfoTypeForString("BUILDING_TRAIT_MARITIME_GLOBAL")),
						(gc.getInfoTypeForString("TRAIT_CREATIVE"), gc.getInfoTypeForString("BUILDING_TRAIT_CREATIVE_GLOBAL")),
						(gc.getInfoTypeForString("TRAIT_PHILOSOPHICAL"), gc.getInfoTypeForString("BUILDING_TRAIT_PHILOSOPHICAL_GLOBAL"))
				]
				(pCity, pIter) = pPlayer.firstCity(False)
				while pCity:
						if not pCity.isNone():
								for (iTrait, iBuilding) in lGlobal:
										if not pPlayer.hasTrait(iTrait) and pCity.isHasBuilding(iBuilding):
												pCity.setNumRealBuilding(iBuilding, 0)
								PAE_City.doCheckTraitBuildings(pCity)
						(pCity, pIter) = pPlayer.nextCity(pIter, False)
				PAE_City.doCheckGlobalTraitBuildings(iPlayer)

		# DawnOfMan nach der Wahl
		if pPlayer.isHuman():
				doDawnOfMan(iPlayer)
