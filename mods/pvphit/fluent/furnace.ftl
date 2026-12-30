mod-title = PvPHit: Furnace Covenant Prototype
mod-windowtitle = OpenRA - PvPHit: Furnace Covenant Prototype

# Mod-local connection identity; account endpoints and authentication logic are unchanged.
label-connecting-panel-title = Connecting to a PvPHit game
label-connecting-to-endpoint = Connecting to PvPHit server { $endpoint }...
label-could-not-connect-to-target = Could not connect to PvPHit server { $target }.
label-connection-failed = PvPHit connection failed
faction-kiln =
    .name = Kiln Directorate
    .description = Rival expeditionary foundries fighting to sustain Veyr's industrial settlements.

actor-fc-tank =
    .name = K-6 Induction Tank
    .description =
        Armored direct-fire vehicle.
        Strong against armor; vulnerable to concentrated fire.
actor-fc-tank-husk = Induction Tank Wreck
actor-fc-scout =
    .name = Relay Scout
    .description =
        Fast reconnaissance and facility capture.
        Capture takes five seconds; scout survives.
actor-fc-hauler =
    .name = Slag Hauler
    .description = Collects mineral slag and delivers it to a processor.
actor-fc-mhq =
    .name = Mobile HQ Carrier
    .description =
        Deploys into a Directorate HQ.
actor-fc-siege =
    .name = Brace Mortar Carrier
    .description =
        Deploy to bombard structures.
        Two-second setup and withdrawal; cannot fire while moving.
actor-fc-cinder =
    .name = Cinder Assault Carrier
    .description =
        Close-range pressure projector.
        Strong against light targets; weak against armor.
actor-fc-cinder-husk = Cinder Carrier Wreck
actor-fc-mhq-husk = Mobile HQ Carrier Wreck
actor-fc-lance =
    .name = L-9 Lance Destroyer
    .description =
        Long-range anti-armor driver with a brief charge.
        Fixed casemate: turns the hull to aim.
actor-fc-lance-husk = Lance Destroyer Wreck
actor-fc-hq =
    .name = Foundry Headquarters
actor-fc-generator =
    .name = Pressure Generator
    .description = Supplies 100 power to the foundry.
actor-fc-processor =
    .name = Slag Processor
    .description =
        Processes mineral slag. Includes one Slag Hauler.
        Requires 30 power.
actor-fc-factory =
    .name = Armor Works
    .description =
        Manufactures Directorate vehicles.
        Requires 50 power.
actor-fc-facility =
    .name = Pressure Metering Station
actor-fc-gatewatch =
    .name = Gatewatch Twin Sentry
    .description = Powered perimeter defense with paired ballistic guns.
        Strong vs. light vehicles and infantry. Medium vs. heavy armor.
        Weak vs. buildings. Cannot target aircraft. Requires power.
actor-fc-spire =
    .name = Crucible Spire
    .description = Induction tower that charges and releases arcs at ground targets.
        Strong vs. vehicles. Weak vs. infantry and buildings.
        Cannot target aircraft. Requires power.
actor-fc-flue =
    .name = Flue Battery Carrier
    .description =
        Mobile anti-air escort.
        Strong against aircraft; weak against ground targets.
actor-fc-flue-husk = Flue Battery Carrier Wreck
actor-fc-sagger =
    .name = Sagger Troop Carrier
    .description =
        Armored transport. Carries up to five soldiers.
        Strong vs. infantry. Weak vs. vehicles and buildings.
        Cannot attack aircraft. Soldiers aboard die with it.
actor-fc-sagger-husk = Sagger Troop Carrier Wreck
actor-fc-fender =
    .name = Kiln Fender
    .description =
        Light barrier. Stops infantry and wheeled vehicles.
        Tracked vehicles can crush it. Does not stop shots.
actor-fc-dynamo =
    .name = Dynamo Hall
    .description =
        Supplies 200 power to the foundry.
        Also counts as a Pressure Generator for construction.
actor-fc-silo =
    .name = Slag Silo
    .description =
        Stores 3000 extra slag. The gauge shows how full your total storage is.
        Uses 10 power. Stored slag is lost if the silo is destroyed.
actor-fc-sounder =
    .name = Sounding Tower
    .description =
        Provides the minimap and sees far. Unlocks advanced vehicles and buildings.
        Requires 40 power. No minimap without power.
