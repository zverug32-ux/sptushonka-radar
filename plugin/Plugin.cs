using System.Collections;
using System.Reflection;
using System.Text.Json;
using BepInEx;
using BepInEx.Unity.IL2CPP;
using EFT;
using HarmonyLib;
using Il2CppInterop.Runtime.Injection;
using SPTushonka.Reflection.Patching;
using UnityEngine;

namespace SptWebRadar;

[BepInPlugin("local.spt.webradar", "SPT Web Radar", "1.0.3")]
[BepInDependency("com.sptushonka.core")]
public sealed class Plugin : BasePlugin
{
    internal static BepInEx.Logging.ManualLogSource Logger = null!;

    public override void Load()
    {
        Logger = Log;
        try
        {
            ClassInjector.RegisterTypeInIl2Cpp<RadarBehaviour>();
            new RaidStartedPatch().Enable();
            Logger.LogInfo("SPT Web Radar 1.0.3 loaded; waiting for raid start.");
        }
        catch (Exception ex)
        {
            Logger.LogError("Could not enable raid-start patch: " + ex);
            throw;
        }
    }
}

internal sealed class RaidStartedPatch : ModulePatch
{
    protected override MethodBase GetTargetMethod()
    {
        return AccessTools.Method(typeof(GameWorld), "OnGameStarted");
    }

    [PatchPostfix]
    public static void Postfix(GameWorld __instance)
    {
        try
        {
            if (__instance == null || __instance.gameObject == null)
                return;

            __instance.gameObject.AddComponent<RadarBehaviour>().Initialize(__instance);
            Plugin.Logger.LogInfo("SPT Web Radar: raid component attached.");
        }
        catch (Exception ex)
        {
            Plugin.Logger.LogError("Could not attach radar component: " + ex);
        }
    }
}

public sealed class RadarBehaviour : MonoBehaviour
{
    public RadarBehaviour(IntPtr ptr) : base(ptr) { }

    private static readonly string Folder = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SPTWebRadar");
    private static readonly string Target = Path.Combine(Folder, "snapshot.json");
    private static readonly Dictionary<(Type, string), MemberInfo?> Members = new();

    private GameWorld? world;
    private float nextPublish;
    private float nextLoot;
    private float nextCorpses;
    private List<object> loot = new();
    private List<object> corpses = new();
    private string lootStatus = "Waiting for loot scan";
    private string corpseStatus = "Waiting for corpse scan";
    private string lastError = "";
    private bool loggedLootDiagnostics;
    private bool loggedActorDiagnostics;
    private bool loggedCorpseDiagnostics;
    private string lastQuestDebug = "";

    public void Initialize(GameWorld gameWorld)
    {
        world = gameWorld;
        nextPublish = 0;
        nextLoot = 0;
        nextCorpses = 0;
    }

    private static object? Get(object? obj, params string[] names)
    {
        if (obj == null) return null;
        foreach (var name in names)
        {
            try
            {
                var key = (obj.GetType(), name);
                if (!Members.TryGetValue(key, out var member))
                {
                    const BindingFlags flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
                    member = (MemberInfo?)key.Item1.GetProperty(name, flags) ?? key.Item1.GetField(name, flags);
                    Members[key] = member;
                }

                var value = member switch
                {
                    PropertyInfo property => property.GetValue(obj),
                    FieldInfo field => field.GetValue(obj),
                    _ => null
                };
                if (value != null) return value;
            }
            catch { }
        }
        return null;
    }

    private static IEnumerable<object> Entries(object? source)
    {
        if (source == null) yield break;

        if (source is IEnumerable enumerable)
        {
            foreach (var entry in enumerable)
            {
                var value = Get(entry, "Value") ?? entry;
                if (value != null) yield return value;
            }
            yield break;
        }

        // Dictionary-like IL2CPP wrappers often expose Values rather than a non-generic IEnumerable.
        var values = Get(source, "Values");
        if (values != null && !ReferenceEquals(values, source))
        {
            foreach (var value in Entries(values)) yield return value;
            yield break;
        }

        var type = source.GetType();
        var countObject = Get(source, "Count", "Length");
        var indexer = type.GetMethod("get_Item", new[] { typeof(int) });
        if (indexer != null && countObject != null)
        {
            var count = 0;
            try { count = Math.Clamp(Convert.ToInt32(countObject), 0, 50000); }
            catch { count = 0; }
            if (count == 0) yield break;
            for (var i = 0; i < count; i++)
            {
                object? entry = null;
                try { entry = indexer.Invoke(source, new object[] { i }); } catch { }
                var value = Get(entry, "Value") ?? entry;
                if (value != null) yield return value;
            }
            yield break;
        }

        // Last resort: use the wrapper's enumerator through reflection.
        object? enumerator = null;
        try { enumerator = type.GetMethod("GetEnumerator", Type.EmptyTypes)?.Invoke(source, null); } catch { }
        if (enumerator == null) yield break;
        var moveNext = enumerator.GetType().GetMethod("MoveNext", Type.EmptyTypes);
        if (moveNext == null) yield break;
        for (var i = 0; i < 50000; i++)
        {
            var moved = false;
            try { moved = Convert.ToBoolean(moveNext.Invoke(enumerator, null)); } catch { break; }
            if (!moved) yield break;
            var entry = Get(enumerator, "Current");
            var value = Get(entry, "Value") ?? entry;
            if (value != null) yield return value;
        }
    }

    private static Vector3? Position(object? obj)
    {
        if (obj == null) return null;
        if (Get(obj, "Position") is Vector3 position && Valid(position)) return position;
        if (obj is Component component && component != null)
        {
            var p = component.transform.position;
            if (Valid(p)) return p;
        }
        if (Get(obj, "transform", "Transform") is Transform transform && transform != null)
        {
            var p = transform.position;
            if (Valid(p)) return p;
        }
        return null;
    }

    private static bool Valid(Vector3 value) =>
        float.IsFinite(value.x) && float.IsFinite(value.y) && float.IsFinite(value.z);

    private static string Text(object? value, string fallback = "") => value?.ToString() ?? fallback;

    private static bool IsTrue(object? value)
    {
        if (value is bool b) return b;
        if (value == null) return false;
        try { return Convert.ToBoolean(value); } catch { return false; }
    }

    private static object? GetItem(object entry)
    {
        var item = Get(entry, "Item", "item");
        if (item != null) return item;
        var owner = Get(entry, "ItemOwner", "Owner", "OwnerItem");
        item = Get(owner, "Item", "item");
        if (item != null) return item;
        return Get(entry, "TemplateId", "Tpl", "Template", "ItemTemplate") != null ? entry : null;
    }

    private static string TemplateId(object item)
    {
        var id = Text(Get(item, "TemplateId", "Tpl"));
        if (!string.IsNullOrWhiteSpace(id)) return id;
        var template = Get(item, "Template", "ItemTemplate");
        id = Text(Get(template, "_id", "Id", "TemplateId"));
        return id;
    }

    private static object? Actor(Player player, bool local)
    {
        var position = Position(player);
        if (position is not Vector3 pos || !Valid(pos)) return null;

        Vector3? direction = Get(player, "LookDirection") is Vector3 direct ? direct : null;
        var source = "look";
        if (direction == null || !Valid(direction.Value) || direction.Value.sqrMagnitude < 0.0001f)
        {
            var movement = Get(player, "MovementContext");
            direction = Get(movement, "LookDirection", "LookDirectionNormalized") is Vector3 movementDirection
                ? movementDirection : null;
            source = "movement";
        }
        if (direction == null || !Valid(direction.Value) || direction.Value.sqrMagnitude < 0.0001f)
        {
            var bones = Get(player, "PlayerBones", "Bones");
            if (Get(bones, "Head") is Transform head && head != null)
            {
                direction = head.forward;
                source = "head";
            }
            else
            {
                direction = player.transform.forward;
                source = "body";
            }
        }

        var profile = Get(player, "Profile");
        var info = Get(profile, "Info");
        var side = Text(Get(info, "Side"), "unknown");
        var role = Text(Get(Get(info, "Settings"), "Role"), Text(Get(info, "Role")));
        var roleLower = role.ToLowerInvariant();
        var isBoss = roleLower.Contains("boss") || roleLower.Contains("follower") || roleLower.Contains("cultist") || roleLower.Contains("raider");
        var isPmc = roleLower.Contains("pmc") || side.Equals("Usec", StringComparison.OrdinalIgnoreCase) || side.Equals("Bear", StringComparison.OrdinalIgnoreCase);
        var kind = local ? "player" : isBoss ? "boss" : isPmc ? "pmc" : side.Equals("Savage", StringComparison.OrdinalIgnoreCase) ? "scav" : "bot";
        var look = direction.GetValueOrDefault();

        return new
        {
            x = pos.x, y = pos.y, z = pos.z,
            dx = Valid(look) ? (float?)look.x : null,
            dz = Valid(look) ? (float?)look.z : null,
            directionSource = source,
            kind,
            side,
            role,
            name = Text(Get(info, "Nickname", "Name"), kind)
        };
    }

    private static IEnumerable<(string Key, object Value)> EntriesWithKeys(object? source)
    {
        if (source == null) yield break;

        if (source is IEnumerable enumerable)
        {
            foreach (var entry in enumerable)
            {
                if (entry == null) continue;
                var key = Text(Get(entry, "Key"));
                var value = Get(entry, "Value") ?? entry;
                if (value != null) yield return (key, value);
            }
            yield break;
        }

        // Some IL2CPP dictionary wrappers expose Values but not the .NET enumerable interface.
        var values = Get(source, "Values");
        if (values != null && !ReferenceEquals(values, source))
        {
            foreach (var entry in EntriesWithKeys(values)) yield return entry;
            yield break;
        }

        var type = source.GetType();
        var countObject = Get(source, "Count", "Length");
        var indexer = type.GetMethod("get_Item", new[] { typeof(int) });
        if (indexer != null && countObject != null)
        {
            var count = 0;
            try { count = Math.Clamp(Convert.ToInt32(countObject), 0, 50000); } catch { }
            for (var i = 0; i < count; i++)
            {
                object? entry = null;
                try { entry = indexer.Invoke(source, new object[] { i }); } catch { }
                if (entry == null) continue;
                var key = Text(Get(entry, "Key"));
                var value = Get(entry, "Value") ?? entry;
                if (value != null) yield return (key, value);
            }
            yield break;
        }

        object? enumerator = null;
        try { enumerator = type.GetMethod("GetEnumerator", Type.EmptyTypes)?.Invoke(source, null); } catch { }
        if (enumerator == null) yield break;
        var moveNext = enumerator.GetType().GetMethod("MoveNext", Type.EmptyTypes);
        if (moveNext == null) yield break;
        for (var i = 0; i < 50000; i++)
        {
            var moved = false;
            try { moved = Convert.ToBoolean(moveNext.Invoke(enumerator, null)); } catch { break; }
            if (!moved) yield break;
            var entry = Get(enumerator, "Current");
            if (entry == null) continue;
            var key = Text(Get(entry, "Key"));
            var value = Get(entry, "Value") ?? entry;
            if (value != null) yield return (key, value);
        }
    }

    private static int? StatusNumber(object? status)
    {
        if (status == null) return null;
        try { return Convert.ToInt32(status); } catch { }
        var value = status.ToString()?.Replace("_", "").Replace(" ", "").ToLowerInvariant();
        return value switch
        {
            "started" => 2,
            "availableforfinish" => 3,
            _ => int.TryParse(value, out var number) ? number : null
        };
    }

    private static (List<object> Active, string Debug) ActiveQuests(Player player)
    {
        var result = new List<object>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var profile = Get(player, "Profile");
        var profileInfo = Get(profile, "Info");
        var pmcData = Get(profile, "PmcData");
        var characterData = Get(profile, "CharacterData");
        var characterPmc = Get(characterData, "PmcData");
        var candidates = new List<(string Name, object? Source)>
        {
            ("Profile.QuestsData", Get(profile, "QuestsData")),
            ("Profile.QuestStatuses", Get(profile, "QuestStatuses")),
            ("Profile.Quests", Get(profile, "Quests")),
            ("Player.QuestsData", Get(player, "QuestsData")),
            ("Profile.Info.QuestsData", Get(profileInfo, "QuestsData", "QuestStatuses", "Quests")),
            ("Profile.PmcData.Quests", Get(pmcData, "Quests", "QuestsData")),
            ("Profile.CharacterData.PmcData.Quests", Get(characterPmc, "Quests", "QuestsData")),
        };

        var sources = new List<string>();
        var samples = new List<string>();
        var scanned = 0;
        foreach (var candidate in candidates)
        {
            if (candidate.Source == null) continue;
            var entries = EntriesWithKeys(candidate.Source).Take(10000).ToList();
            if (entries.Count == 0)
            {
                var nested = Get(candidate.Source, "Quests", "Statuses", "QuestStatuses", "Values", "Data");
                if (nested != null && !ReferenceEquals(nested, candidate.Source))
                    entries = EntriesWithKeys(nested).Take(10000).ToList();
            }
            if (entries.Count == 0) continue;
            sources.Add(candidate.Name + "[" + candidate.Source.GetType().Name + "]");
            scanned += entries.Count;

            foreach (var entry in entries)
            {
                var quest = entry.Value;
                var id = Text(Get(quest, "qid", "Qid", "QuestId", "Id", "_id"), entry.Key);
                var statusObject = Get(quest, "status", "Status");
                var status = StatusNumber(statusObject);
                if (samples.Count < 8 && !string.IsNullOrWhiteSpace(id))
                    samples.Add(id + ":" + (status?.ToString() ?? Text(statusObject, "?")));
                if (string.IsNullOrWhiteSpace(id) || status is not (2 or 3) || !seen.Add(id))
                    continue;

                var completed = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                var completedSource = Get(quest, "completedConditions", "CompletedConditions", "completedConditionIds");
                foreach (var conditionEntry in EntriesWithKeys(completedSource))
                {
                    var condition = conditionEntry.Value;
                    var conditionId = Text(
                        Get(condition, "id", "Id", "conditionId", "ConditionId"),
                        conditionEntry.Key
                    );
                    if (string.IsNullOrWhiteSpace(conditionId)) conditionId = Text(condition);
                    if (!string.IsNullOrWhiteSpace(conditionId)) completed.Add(conditionId);
                }
                result.Add(new { id, status, completedConditionIds = completed.ToList() });
            }
        }

        var debug = "sources=" + (sources.Count == 0 ? "none" : string.Join(",", sources))
            + "; scanned=" + scanned
            + "; active=" + result.Count
            + "; sample=" + (samples.Count == 0 ? "none" : string.Join(",", samples));
        return (result, debug);
    }

    private static Dictionary<string, int> HideoutLevels(Player player)
    {
        var result = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        try
        {
            var profile = Get(player, "Profile");
            var hideout = Get(profile, "Hideout");
            var areas = Get(hideout, "Areas");
            foreach (var area in Entries(areas))
            {
                var type = Get(area, "type", "Type", "id", "Id");
                var level = Get(area, "level", "Level");
                if (type == null || level == null) continue;
                var key = type.ToString();
                if (string.IsNullOrWhiteSpace(key)) continue;
                try
                {
                    result[key] = Math.Max(0, Convert.ToInt32(level));
                }
                catch { }
            }
        }
        catch { }
        return result;
    }

    private static Player? ResolvePlayer(object? candidate)
    {
        if (candidate is Player player) return player;
        var nested = Get(candidate, "Player", "OwnerPlayer", "ObservedPlayer", "ClientPlayer", "PlayerObject");
        if (nested is Player resolved) return resolved;
        return Get(nested, "Player", "OwnerPlayer") as Player;
    }

    private static bool IsCorpseObject(object? candidate)
    {
        if (candidate == null) return false;
        var typeName = candidate.GetType().Name.ToLowerInvariant();
        return typeName.Contains("corpse") || typeName.Contains("deadbody") ||
               typeName.Contains("playerbody") ||
               IsTrue(Get(candidate, "IsCorpse", "IsPlayerCorpse", "IsDeadBody"));
    }

    private static (string ownerKind, string ownerType, string side, string role, string name, string profileId) CorpseIdentity(
        object body, Player? player)
    {
        var profile = Get(player, "Profile") ??
                      Get(body, "Profile", "PlayerProfile", "OwnerProfile", "ProfileData");
        var info = Get(profile, "Info") ?? Get(body, "Info");
        var settings = Get(info, "Settings");
        var side = Text(Get(info, "Side") ?? Get(profile, "Side") ?? Get(body, "Side"), "unknown");
        var role = Text(Get(settings, "Role") ?? Get(info, "Role") ?? Get(body, "Role"));
        var lowerRole = role.ToLowerInvariant();
        var isBoss = lowerRole.Contains("boss") || lowerRole.Contains("follower") ||
                     lowerRole.Contains("cultist") || lowerRole.Contains("raider");
        var isPmc = lowerRole.Contains("pmc") ||
                    side.Equals("Usec", StringComparison.OrdinalIgnoreCase) ||
                    side.Equals("Bear", StringComparison.OrdinalIgnoreCase);
        var ownerKind = isBoss ? "boss" : isPmc ? "pmc" :
            side.Equals("Savage", StringComparison.OrdinalIgnoreCase) ? "scav" : "unknown";
        var aiValue = Get(player, "IsAI") ?? Get(body, "IsAI");
        var ownerType = aiValue is bool isAi
            ? (isAi ? "bot" : "player")
            : (ownerKind == "boss" || ownerKind == "scav" || ownerKind == "pmc" ? "bot" : "unknown");

        var name = Text(
            Get(info, "Nickname", "Name") ??
            Get(profile, "Nickname", "Name") ??
            Get(body, "OwnerName", "PlayerName", "Nickname", "Name", "name"),
            "Неизвестно");
        if (string.IsNullOrWhiteSpace(name) ||
            name.Contains("corpse", StringComparison.OrdinalIgnoreCase) ||
            name.Contains("body", StringComparison.OrdinalIgnoreCase))
            name = "Неизвестно";

        var profileId = Text(
            Get(profile, "Id", "ProfileId", "_id") ??
            Get(body, "ProfileId", "ProfileID") ??
            Get(player, "Id"));
        return (ownerKind, ownerType, side, role, name, profileId);
    }

    private static void AddCorpseRecord(
        object body,
        Player? owner,
        string source,
        bool forceCorpse,
        List<object> target,
        HashSet<string> seen,
        ref int candidates,
        ref int unresolved)
    {
        if (owner == null && !forceCorpse && !IsCorpseObject(body)) return;

        candidates++;
        var position = Position(body) ??
                       Position(Get(body, "GameObject", "gameObject", "Root", "Transform", "transform")) ??
                       Position(owner);
        if (position is not Vector3 pos || !Valid(pos))
        {
            unresolved++;
            return;
        }

        var identity = CorpseIdentity(body, owner);
        var identityKey = !string.IsNullOrWhiteSpace(identity.profileId)
            ? identity.profileId
            : (owner != null ? owner.GetHashCode().ToString() : body.GetHashCode().ToString());
        var key = $"{identityKey}:{MathF.Round(pos.x, 1)}:{MathF.Round(pos.y, 1)}:{MathF.Round(pos.z, 1)}";
        if (!seen.Add(key)) return;

        target.Add(new
        {
            x = pos.x,
            y = pos.y,
            z = pos.z,
            kind = "corpse",
            ownerKind = identity.ownerKind,
            ownerType = identity.ownerType,
            side = identity.side,
            role = identity.role,
            name = identity.name,
            profileId = identity.profileId,
            source
        });
    }

    private static void AddPlayerCorpse(
        Player player,
        string source,
        List<object> target,
        HashSet<string> seen,
        ref int candidates,
        ref int unresolved)
    {
        var corpse = Get(player, "Corpse", "corpse", "PlayerCorpse");
        var aliveValue = Get(player, "IsAlive");
        var deadValue = Get(player, "IsDead", "Dead");
        var explicitlyDead = (aliveValue is bool alive && !alive) || IsTrue(deadValue);
        if (corpse == null && !explicitlyDead) return;

        AddCorpseRecord(corpse ?? (object)player, player, source, true,
            target, seen, ref candidates, ref unresolved);
    }

    private void ScanCorpses(GameWorld gameWorld)
    {
        var result = new List<object>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var collections = 0;
        var candidates = 0;
        var unresolved = 0;
        const BindingFlags flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;

        var candidateMembers = gameWorld.GetType().GetMembers(flags)
            .Where(member => member is FieldInfo ||
                (member is PropertyInfo property && property.GetIndexParameters().Length == 0))
            .Where(member =>
            {
                var name = member.Name.ToLowerInvariant();
                return name.Contains("player") || name.Contains("corpse") ||
                       name.Contains("dead") || name.Contains("registered") ||
                       name == "dictionary_0" || name == "lootlist";
            })
            .ToArray();

        foreach (var member in candidateMembers)
        {
            object? source = null;
            try { source = Get(gameWorld, member.Name); } catch { }
            if (source == null) continue;
            collections++;

            var memberName = member.Name.ToLowerInvariant();
            var corpseCollection = memberName.Contains("corpse") ||
                                   memberName.Contains("deadbody") ||
                                   memberName.Contains("playerbody");

            if (source is Player directPlayer)
            {
                AddPlayerCorpse(directPlayer, member.Name, result, seen,
                    ref candidates, ref unresolved);
                continue;
            }
            if (source is string || source.GetType().IsPrimitive || source.GetType().IsEnum)
                continue;

            foreach (var entry in Entries(source))
            {
                var player = ResolvePlayer(entry);
                if (player != null)
                {
                    AddPlayerCorpse(player, member.Name, result, seen,
                        ref candidates, ref unresolved);
                    continue;
                }

                if (corpseCollection || IsCorpseObject(entry))
                {
                    var owner = ResolvePlayer(Get(entry, "Player", "Owner", "OwnerPlayer", "SourcePlayer"));
                    AddCorpseRecord(entry, owner, member.Name, corpseCollection,
                        result, seen, ref candidates, ref unresolved);
                }
            }
        }

        corpses = result;
        corpseStatus = $"Трупы: {result.Count}; источники: {collections}; кандидаты: {candidates}; без координат: {unresolved}";

        if (!loggedCorpseDiagnostics)
        {
            loggedCorpseDiagnostics = true;
            var names = string.Join(", ", candidateMembers.Select(member => member.Name).Distinct().Take(30));
            Plugin.Logger.LogInfo("SPT Web Radar corpse discovery members: " +
                (names.Length == 0 ? "none" : names));
            Plugin.Logger.LogInfo("SPT Web Radar corpse scan: " + corpseStatus);
        }
    }

    private void ScanLoot(GameWorld gameWorld)
    {
        var lootList = Get(gameWorld, "LootList");
        var lootItems = Get(gameWorld, "LootItems");
        var itemOwners = Get(gameWorld, "ItemOwners");
        var result = new List<object>();
        var dedupe = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var listCount = 0;
        var dictionaryCount = 0;
        var ownerCount = 0;
        var unresolved = 0;

        void ScanSource(object? source, string sourceName)
        {
            if (source == null) return;
            if (sourceName == "LootList")
            {
                foreach (var entry in Entries(source))
                {
                    listCount++;
                    AddLoot(entry);
                }
            }
            else
            {
                var values = Get(source, "Values") ?? source;
                foreach (var entry in Entries(values))
                {
                    if (sourceName == "ItemOwners") ownerCount++;
                    else dictionaryCount++;
                    AddLoot(entry);
                }
            }
        }

        void AddLoot(object entry)
        {
            try
            {
                var item = GetItem(entry);
                if (item == null)
                {
                    unresolved++;
                    return;
                }
                var position = Position(entry) ?? Position(Get(entry, "ItemOwner", "Owner")) ?? Position(item);
                if (position is not Vector3 pos || !Valid(pos))
                {
                    unresolved++;
                    return;
                }
                var id = TemplateId(item);
                if (string.IsNullOrWhiteSpace(id))
                {
                    unresolved++;
                    return;
                }
                var count = 1;
                try { count = Math.Max(1, Convert.ToInt32(Get(item, "StackObjectsCount") ?? 1)); } catch { }
                var key = $"{id}:{MathF.Round(pos.x, 1)}:{MathF.Round(pos.y, 1)}:{MathF.Round(pos.z, 1)}";
                if (!dedupe.Add(key)) return;
                var template = Get(item, "Template", "ItemTemplate");
                var questItem = IsTrue(Get(template, "QuestItem") ?? Get(item, "QuestItem"));
                result.Add(new { x = pos.x, y = pos.y, z = pos.z, id, count, questItem });
            }
            catch { unresolved++; }
        }

        ScanSource(lootList, "LootList");
        ScanSource(lootItems, "LootItems");
        ScanSource(itemOwners, "ItemOwners");
        loot = result;
        lootStatus = $"LootList: {listCount}; LootItems: {dictionaryCount}; ItemOwners: {ownerCount}; loose items: {result.Count}; unresolved: {unresolved}";

        if (!loggedLootDiagnostics)
        {
            loggedLootDiagnostics = true;
            Plugin.Logger.LogInfo("SPT Web Radar loot scan: " + lootStatus);
            if (lootList == null && lootItems == null && itemOwners == null)
            {
                var names = string.Join(", ", gameWorld.GetType().GetMembers(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                    .Select(m => m.Name).Where(n => n.Contains("loot", StringComparison.OrdinalIgnoreCase)).Distinct().Take(20));
                Plugin.Logger.LogWarning("No LootList/LootItems property found. GameWorld loot members: " + (names.Length == 0 ? "none" : names));
            }
        }
    }

    private void Publish(object data)
    {
        Directory.CreateDirectory(Folder);
        var json = JsonSerializer.Serialize(data);
        var temp = Target + ".tmp";
        File.WriteAllText(temp, json);
        File.Move(temp, Target, true);
    }

    public void Update()
    {
        var now = Time.unscaledTime;
        if (now < nextPublish) return;
        nextPublish = now + 0.20f;

        try
        {
            if (world == null)
            {
                world = UnityEngine.Object.FindObjectOfType<GameWorld>();
                if (world == null) { Publish(new { active = false }); return; }
            }

            var player = Get(world, "MainPlayer", "LocalPlayer") as Player;
            if (player == null)
            {
                loot.Clear();
                corpses.Clear();
                corpseStatus = "Нет активного рейда";
                Publish(new { active = false });
                return;
            }

            var me = Actor(player, true);
            if (me == null)
            {
                Publish(new { active = false, error = "Could not read local player transform" });
                return;
            }

            var bots = new List<object>();
            var alive = Get(world, "AllAlivePlayersList", "AllAlivePlayers", "Players");
            var botCandidates = 0;
            if (alive != null)
            {
                foreach (var candidate in Entries(alive))
                {
                    if (candidate is not Player bot || bot == player) continue;
                    botCandidates++;
                    try
                    {
                        var aiFlag = Get(bot, "IsAI");
                        // SPT solo: non-local actors in AllAlivePlayersList are AI if this build
                        // does not expose IsAI through its generated interop wrapper.
                        if (aiFlag is bool ai && !ai) continue;
                        var actor = Actor(bot, false);
                        if (actor != null) bots.Add(actor);
                    }
                    catch { }
                }
            }
            var botStatus = alive == null ? "AllAlivePlayersList unavailable" : $"Player entries: {botCandidates}; bots exported: {bots.Count}";
            if (alive == null && !loggedActorDiagnostics)
            {
                loggedActorDiagnostics = true;
                var names = string.Join(", ", world.GetType().GetMembers(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                    .Select(m => m.Name).Where(n => n.Contains("player", StringComparison.OrdinalIgnoreCase)).Distinct().Take(20));
                Plugin.Logger.LogWarning("SPT Web Radar player list not found. GameWorld player members: " + (names.Length == 0 ? "none" : names));
            }

            if (now >= nextLoot)
            {
                nextLoot = now + 1.5f;
                ScanLoot(world);
            }

            if (now >= nextCorpses)
            {
                nextCorpses = now + 1.0f;
                ScanCorpses(world);
            }

            var questSnapshot = ActiveQuests(player);
            var activeQuests = questSnapshot.Active;
            var questIds = activeQuests.Select(q => Text(Get(q, "id"))).Where(id => !string.IsNullOrWhiteSpace(id)).ToList();
            var questDebug = questSnapshot.Debug;
            if (!string.Equals(questDebug, lastQuestDebug, StringComparison.Ordinal))
            {
                lastQuestDebug = questDebug;
                Plugin.Logger.LogInfo("SPT Web Radar quest scan: " + questDebug);
            }
            var hideoutLevels = HideoutLevels(player);
            Publish(new
            {
                active = true,
                map = Text(Get(world, "LocationId"), "unknown"),
                player = me,
                bots,
                botStatus,
                corpses,
                corpseStatus,
                loot,
                lootStatus,
                questIds,
                activeQuests,
                questDebug,
                hideoutLevels
            });
            lastError = "";
        }
        catch (Exception ex)
        {
            if (lastError != ex.Message)
            {
                lastError = ex.Message;
                Plugin.Logger.LogWarning("SPT Web Radar update: " + ex);
            }
            try { Publish(new { active = false, error = ex.Message }); } catch { }
        }
    }

    public void OnDestroy()
    {
        try { Publish(new { active = false }); } catch { }
    }
}
