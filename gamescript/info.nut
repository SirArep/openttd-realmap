class RealmapBuilder extends GSInfo {
	function GetAuthor()      { return "openttd-realmap"; }
	function GetName()        { return "RealmapBuilder"; }
	function GetShortName()   { return "RMBL"; }
	function GetDescription() { return "Fills a prepared map with towns, industries and forests."; }
	function GetVersion()     { return 1; }
	function GetDate()        { return "2026-12-26"; }
	function CreateInstance() { return "RealmapBuilder"; }
	function GetAPIVersion()  { return "16"; }
}

RegisterGS(RealmapBuilder());
