using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using MmodaPrintAgent.Models;

namespace MmodaPrintAgent.Services;

public static class ConfigStore
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
    };

    private static string ConfigDirectory =>
        Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
            "MmodaPrintAgent"
        );

    public static string ConfigFilePath => Path.Combine(ConfigDirectory, "config.json");

    public static AgentConfig Load()
    {
        try
        {
            if (!File.Exists(ConfigFilePath))
            {
                return new AgentConfig();
            }

            string json = File.ReadAllText(ConfigFilePath, Encoding.UTF8);
            var config = JsonSerializer.Deserialize<AgentConfig>(json, JsonOptions) ?? new AgentConfig();

            if (string.IsNullOrWhiteSpace(config.AgentId))
            {
                config.AgentId = Guid.NewGuid().ToString("N");
            }

            config.DbPassword = DecryptPassword(config.EncryptedDbPassword);
            return config;
        }
        catch
        {
            return new AgentConfig();
        }
    }

    public static void Save(AgentConfig config)
    {
        Directory.CreateDirectory(ConfigDirectory);
        config.EncryptedDbPassword = EncryptPassword(config.DbPassword);
        string json = JsonSerializer.Serialize(config, JsonOptions);
        File.WriteAllText(ConfigFilePath, json, Encoding.UTF8);
    }

    private static string EncryptPassword(string plainText)
    {
        if (string.IsNullOrEmpty(plainText))
        {
            return string.Empty;
        }

        byte[] raw = Encoding.UTF8.GetBytes(plainText);
        byte[] encrypted = ProtectedData.Protect(raw, null, DataProtectionScope.CurrentUser);
        return Convert.ToBase64String(encrypted);
    }

    private static string DecryptPassword(string encryptedBase64)
    {
        if (string.IsNullOrWhiteSpace(encryptedBase64))
        {
            return string.Empty;
        }

        try
        {
            byte[] encrypted = Convert.FromBase64String(encryptedBase64);
            byte[] raw = ProtectedData.Unprotect(encrypted, null, DataProtectionScope.CurrentUser);
            return Encoding.UTF8.GetString(raw);
        }
        catch
        {
            return string.Empty;
        }
    }
}
