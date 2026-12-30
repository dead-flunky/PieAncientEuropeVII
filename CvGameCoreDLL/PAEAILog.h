#pragma once

#ifndef PAEAILog_h
#define PAEAILog_h

// 7.23 KI-Entscheidungsprotokoll Logs/PAE_AI_Decisions.log
// Schalter PAE_AI_LOG in GlobalDefinesAlt.xml: 0 aus, 1 Entscheidungen, 2 auch Alternativen und Ablehnungen
// Schreibt nur mit LoggingEnabled = 1 in der CivilizationIV.ini

#define PAE_AI_LOG_ON(iLevel) (GC.getPAEAILog() >= (iLevel))

// Zeile mit Rundennummer schreiben, printf-Format
void PAEAILog(const char* szFormat, ...);

// Kurzname fuer das Log, z. B. ROME/T3 bzw. ROME/P3
CvString PAEAILogTeam(TeamTypes eTeam);
CvString PAEAILogPlayer(PlayerTypes ePlayer);
CvString PAEAILogCapital(PlayerTypes ePlayer); // 7.23 Hauptstadt in Klammern oder leer
const char* PAEAILogWarPlan(WarPlanTypes eWarPlan);
const char* PAEAILogDenial(DenialTypes eDenial);
CvString PAEAILogName(const wchar* szName); // Umlaute als Windows-1252
bool PAEAILogAllianceChanged(PlayerTypes eAsker, PlayerTypes eAsked, TeamTypes eTarget, int iDenial);
CvString PAEAILogPythonCaller(); // Datei.Funktion des aufrufenden Python-Codes
// 7.23 true nur beim ersten Aufruf je Spieler, Feld und Art in dieser Runde, Art 0 bis 15
bool PAEAILogOncePerTurn(PlayerTypes ePlayer, const CvPlot* pPlot, int iType);
extern int g_aiPAELogResearch[MAX_PLAYERS];

// 7.23 Grosse Persoenlichkeiten: Grund merkt sich die KI vor dem Auftrag, die Zeile kommt beim Verbrauch
bool PAEIsGreatPerson(const CvUnit* pUnit);
void PAEAILogGreatReason(const CvUnit* pUnit, const char* szFormat, ...);
void PAEAILogGreatPerson(const CvUnit* pUnit, const char* szFormat, ...);
void PAEAILogGreatKilled(const CvUnit* pUnit, PlayerTypes ePlayer); // Tod ohne Zeile vorher

// Merker fuer Eintraege nur bei Wechsel, werden in CvGame::reset geleert
extern bool g_abPAELogWarBrake[MAX_TEAMS];
extern bool g_abPAELogHegemon[MAX_CIV_TEAMS][MAX_CIV_TEAMS];
extern int g_aiPAELogOverstretch[MAX_PLAYERS];
extern CvString g_aszPAELogWarCheck[MAX_TEAMS];
extern int g_aiPAELogStrategy[MAX_PLAYERS];
void PAEAILogReset();

// 7.23 nach BBAI-Vorbild
CvString PAEAILogStrategyNames(int iHash);
void PAEAILogStrategy(PlayerTypes ePlayer, int iHash);
void PAEAILogStatus(PlayerTypes ePlayer, int iStrategyHash);
void PAEAILogTrade(const TradeData& trade, PlayerTypes eFromPlayer, PlayerTypes eToPlayer);

// 7.24 Begleitschutz fuer wartende Siedler und Einheiten-Log
bool PAESettlerNeedsEscort(const CvUnit* pUnit); // Siedler wartet in einer Stadt auf Begleitschutz
int PAECountCityGuards(const CvPlot* pPlot, PlayerTypes ePlayer, const CvUnit* pSkip); // Wachen ohne Siedler-Gruppen
void PAEOnUnitTrained(CvCity* pCity, CvUnit* pUnit); // fertige Einheit: Log mit Zweck, Begleitschutz
void PAELogGuardLeaves(const CvUnit* pUnit, const CvPlot* pOldPlot, const CvPlot* pNewPlot); // Stadtwache zieht ab

#endif	// PAEAILog_h
